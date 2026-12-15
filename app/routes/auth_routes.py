import re
from urllib.parse import urlsplit

from authlib.integrations.base_client.errors import OAuthError
from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_user, logout_user
from flask_wtf.csrf import generate_csrf
from werkzeug.security import check_password_hash, generate_password_hash

from app.repositories.user_repository import DuplicateUserError

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128


def _safe_next(value):
    if not value:
        return "/"
    parts = urlsplit(value)
    if (
        parts.scheme
        or parts.netloc
        or "\\" in value
        or not value.startswith("/")
        or value.startswith("//")
    ):
        return "/"
    return value


def _login_page(template, error=None):
    return render_template(
        template,
        error=error,
        google_enabled=bool(current_app.config.get("GOOGLE_CLIENT_ID")
                            and current_app.config.get("GOOGLE_CLIENT_SECRET")),
        next_url=_safe_next(request.values.get("next")),
        password_min_length=MIN_PASSWORD_LENGTH,
        password_max_length=MAX_PASSWORD_LENGTH,
    )


@auth_bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(_safe_next(request.args.get("next")))
    return _login_page("auth/login.html")


@auth_bp.post("/login")
def login_post():
    email = str(request.form.get("email") or "").strip().lower()
    password = str(request.form.get("password") or "")
    user = current_app.extensions["user_repository"].get_by_email(email)
    if (
        not user
        or not user.password_hash
        or len(password) > MAX_PASSWORD_LENGTH
        or not check_password_hash(user.password_hash, password)
    ):
        return _login_page("auth/login.html", "Email or password is incorrect."), 401

    next_url = _safe_next(request.form.get("next"))
    session.clear()
    login_user(user)
    session.permanent = True
    return redirect(next_url)


@auth_bp.get("/register")
def register():
    if current_user.is_authenticated:
        return redirect("/")
    return _login_page("auth/register.html")


@auth_bp.post("/register")
def register_post():
    email = str(request.form.get("email") or "").strip().lower()
    display_name = str(request.form.get("display_name") or "").strip()
    password = str(request.form.get("password") or "")
    confirm = str(request.form.get("confirm_password") or "")

    if not EMAIL_RE.fullmatch(email) or len(email) > 254:
        return _login_page("auth/register.html", "Enter a valid email address."), 400
    if not display_name or len(display_name) > 100:
        return _login_page("auth/register.html", "Enter your name (up to 100 characters)."), 400
    if len(password) < MIN_PASSWORD_LENGTH:
        return _login_page(
            "auth/register.html",
            f"Choose a password with at least {MIN_PASSWORD_LENGTH} characters.",
        ), 400
    if len(password) > MAX_PASSWORD_LENGTH:
        return _login_page(
            "auth/register.html",
            f"Choose a password with no more than {MAX_PASSWORD_LENGTH} characters.",
        ), 400
    if password != confirm:
        return _login_page("auth/register.html", "The passwords do not match."), 400

    try:
        user = current_app.extensions["user_repository"].create_password_user(
            email,
            display_name,
            generate_password_hash(password),
        )
    except DuplicateUserError as exc:
        return _login_page("auth/register.html", str(exc)), 409

    session.clear()
    login_user(user)
    session.permanent = True
    return redirect("/")


@auth_bp.post("/logout")
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("auth.login"))


@auth_bp.get("/csrf")
def csrf_token():
    response = jsonify({"csrf_token": generate_csrf()})
    response.headers["Cache-Control"] = "no-store"
    return response


@auth_bp.get("/me")
def account_details():
    if current_app.config.get("LOGIN_DISABLED"):
        return jsonify({"display_name": "Demo mode", "demo": True})
    return jsonify({
        "display_name": current_user.display_name,
        "email": current_user.email,
    })


@auth_bp.get("/google")
def google_login():
    google = current_app.extensions["oauth"].create_client("google")
    if google is None:
        return _login_page("auth/login.html", "Google sign-in is not configured yet."), 503
    session["auth_next_url"] = _safe_next(request.args.get("next"))
    redirect_uri = current_app.config.get("GOOGLE_REDIRECT_URI") or url_for(
        "auth.google_callback", _external=True
    )
    return google.authorize_redirect(redirect_uri)


@auth_bp.get("/google/callback")
def google_callback():
    google = current_app.extensions["oauth"].create_client("google")
    if google is None:
        return _login_page("auth/login.html", "Google sign-in is not configured yet."), 503
    try:
        token = google.authorize_access_token()
    except OAuthError:
        return _login_page("auth/login.html", "Google sign-in could not be completed."), 400

    user_info = token.get("userinfo")
    if not user_info or user_info.get("email_verified") is not True:
        return _login_page("auth/login.html", "Google did not verify the email address."), 403
    google_sub = str(user_info.get("sub") or "")
    email = str(user_info.get("email") or "").strip().lower()
    if not google_sub or not EMAIL_RE.fullmatch(email):
        return _login_page("auth/login.html", "Google did not return a valid account."), 400

    try:
        user = current_app.extensions["user_repository"].get_or_link_google_user(
            google_sub,
            email,
            str(user_info.get("name") or email)[:100],
        )
    except DuplicateUserError as exc:
        return _login_page("auth/login.html", str(exc)), 409

    next_url = _safe_next(session.pop("auth_next_url", "/"))
    session.clear()
    login_user(user)
    session.permanent = True
    return redirect(next_url)
