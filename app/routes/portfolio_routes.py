from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user

from app.services.portfolio_service import PortfolioValidationError
from app.utils.mongo_utils import serialize

portfolio_bp = Blueprint("portfolio", __name__)


def _service():
    return current_app.extensions["portfolio_service"]


def _user_id():
    if current_user.is_authenticated:
        return current_user.get_id()
    return current_app.config.get("DEFAULT_USER_ID", "local-user")


def _body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise PortfolioValidationError("Request body must be a JSON object.")
    return data


@portfolio_bp.get("/api/portfolio")
def portfolio_summary():
    return jsonify(serialize(_service().summary(_user_id())))


@portfolio_bp.post("/api/portfolio/buy")
def buy_shares():
    try:
        data = _body()
        transaction = _service().buy(
            data.get("stock_symbol"),
            data.get("quantity"),
            data.get("price"),
            _user_id(),
        )
        return jsonify(serialize(transaction)), 201
    except PortfolioValidationError as exc:
        return jsonify({"error": str(exc)}), 400


@portfolio_bp.post("/api/portfolio/sell")
def sell_shares():
    try:
        data = _body()
        transaction = _service().sell(
            data.get("stock_symbol"),
            data.get("quantity"),
            data.get("price"),
            _user_id(),
        )
        return jsonify(serialize(transaction)), 201
    except PortfolioValidationError as exc:
        return jsonify({"error": str(exc)}), 400


@portfolio_bp.get("/api/transactions")
def list_transactions():
    transactions = _service().transactions(_user_id())
    return jsonify({"transactions": serialize(transactions)})


@portfolio_bp.get("/api/dashboard")
def dashboard():
    user_id = _user_id()
    portfolio = _service().summary(user_id)
    watchlist = current_app.extensions["watchlist_service"].list(
        user_id
    )
    alerts = current_app.extensions["alert_service"].list_alerts(user_id=user_id)
    notifications = current_app.extensions["notification_service"].list(user_id)
    return jsonify(serialize({
        "portfolio": portfolio,
        "watchlist": watchlist,
        "alerts": alerts,
        "notifications": notifications,
    }))
