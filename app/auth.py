from datetime import timedelta

from authlib.integrations.flask_client import OAuth
from flask import current_app, jsonify, redirect, request, url_for
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect

from app.repositories.user_repository import UserRepository


def init_auth(app, db):
    secret_key = app.config.get("SECRET_KEY")
    if not secret_key or secret_key == "replace_with_a_random_secret":
        if app.config.get("TESTING"):
            app.config["SECRET_KEY"] = "test-only-session-key"
        else:
            raise RuntimeError(
                "Set a generated SECRET_KEY in the environment before starting the app."
            )

    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
    app.config.setdefault("PERMANENT_SESSION_LIFETIME", timedelta(hours=8))
    app.config.setdefault("WTF_CSRF_TIME_LIMIT", 3600)
    if app.config.get("TESTING"):
        app.config.setdefault("WTF_CSRF_ENABLED", False)
        app.config.setdefault("LOGIN_DISABLED", True)

    users = UserRepository(db)
    app.extensions["user_repository"] = users

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"

    @login_manager.user_loader
    def load_user(user_id):
        return app.extensions["user_repository"].get_by_id(user_id)

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/api/"):
            return jsonify({"error": "Please sign in to continue."}), 401
        return redirect(url_for("auth.login", next=request.full_path))

    login_manager.init_app(app)

    csrf = CSRFProtect()
    csrf.init_app(app)
    app.extensions["csrf"] = csrf

    oauth = OAuth(app)
    if app.config.get("GOOGLE_CLIENT_ID") and app.config.get("GOOGLE_CLIENT_SECRET"):
        oauth.register(
            name="google",
            client_id=app.config["GOOGLE_CLIENT_ID"],
            client_secret=app.config["GOOGLE_CLIENT_SECRET"],
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )
    app.extensions["oauth"] = oauth

    @app.before_request
    def require_authentication():
        if current_app.config.get("LOGIN_DISABLED"):
            return None
        public_endpoints = {
            "auth.login",
            "auth.login_post",
            "auth.register",
            "auth.register_post",
            "auth.logout",
            "auth.google_login",
            "auth.google_callback",
            "auth.csrf_token",
            "frontend.health",
            "frontend.ready",
            "frontend.static",
        }
        if request.endpoint is None or request.endpoint in public_endpoints:
            return None
        if current_user.is_authenticated:
            return None
        if request.path.startswith("/api/"):
            return jsonify({"error": "Please sign in to continue."}), 401
        return redirect(url_for("auth.login", next=request.full_path))

    from app.routes.auth_routes import auth_bp

    app.register_blueprint(auth_bp)
