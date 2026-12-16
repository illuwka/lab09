"""Точка входу застосунку LOQ Market: конфігурація Flask, ініціалізація БД та реєстрація Blueprint."""
import hmac
import os
import secrets
import sqlite3
from pathlib import Path

from flasgger import Swagger
from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

import models
import seed_data
from routes import admin_bp, api_bp, api_v1_bp, api_v2_bp, auth_bp, feedback_bp, shop_bp
from routes.api import SWAGGER_CONFIG, SWAGGER_TEMPLATE
from routes.api_common import API_ERROR_CODES, v2_error_response

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})
app.config["SECRET_KEY"] = (
    os.environ.get("SECRET_KEY")
    or os.environ.get("LOQ_MARKET_SECRET_KEY", "loq-market-development-key")
)
app.json.ensure_ascii = False
app.json.sort_keys = False
default_db_path = str(Path(app.instance_path) / "loq_market.sqlite3")
app.config["DATABASE"] = os.environ.get("DATABASE_PATH") or os.environ.get("DATABASE", default_db_path)
Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

models.init_app(app)

with app.app_context():
    models.init_db()
    seed_data.seed()

app.register_blueprint(auth_bp)
app.register_blueprint(feedback_bp)
app.register_blueprint(shop_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(api_bp)
app.register_blueprint(api_v1_bp)
app.register_blueprint(api_v2_bp)

swagger = Swagger(app, config=SWAGGER_CONFIG, template=SWAGGER_TEMPLATE)


API_ERROR_MESSAGES = {
    400: "Некоректний запит",
    401: "Потрібна автентифікація",
    403: "Доступ заборонено",
    404: "Ресурс не знайдено",
    405: "Метод не дозволений для цієї адреси",
    409: "Конфлікт даних під час виконання запиту",
    415: "Непідтримуваний тип даних (очікується application/json)",
    422: "Неможливо обробити передані дані",
    500: "Внутрішня помилка сервера",
    503: "Сервіс тимчасово недоступний",
}


def _is_api_request():
    return request.path == "/api" or request.path.startswith("/api/")


def _is_api_v2_request():
    return request.path == "/api/v2" or request.path.startswith("/api/v2/")


@app.errorhandler(HTTPException)
def handle_http_error(error):
    """Для адрес /api/... повертає JSON-помилку, для вебсторінок — стандартну відповідь."""
    if _is_api_request():
        status = error.code or 500
        message = API_ERROR_MESSAGES.get(status, error.description or "Помилка запиту")
        if _is_api_v2_request():
            return v2_error_response(message, status, API_ERROR_CODES.get(status, "API_ERROR"))
        return jsonify({"error": message}), status
    return error


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    """Перехоплює непередбачені помилки на /api/... і повертає JSON зі статусом 500."""
    if _is_api_request():
        app.logger.exception("Непередбачена помилка API", exc_info=error)
        if _is_api_v2_request():
            return v2_error_response(API_ERROR_MESSAGES[500], 500, "INTERNAL_SERVER_ERROR")
        return jsonify({"error": API_ERROR_MESSAGES[500]}), 500
    raise error


@app.before_request
def load_current_user_and_protect_admin():
    user_id = session.get("user_id")
    g.current_user = models.get_user(user_id) if user_id else None
    if user_id and g.current_user is None:
        session.clear()

    endpoint = request.endpoint or ""
    if endpoint.startswith("admin."):
        if not models.has_admin():
            return redirect(url_for("auth.setup_admin"))
        if g.current_user is None:
            return redirect(url_for("auth.login", next=request.path))
        if g.current_user["role"] != "admin":
            abort(403)


@app.context_processor
def inject_user_navigation():
    return {
        "current_user": getattr(g, "current_user", None),
        "admin_setup_required": not models.has_admin(),
    }


@app.route("/")
def home():
    products = [product for product in models.get_products() if product["image_url"]]
    roulette_prizes = [product for product in products if float(product["price"]) <= 50]
    latest_wins = models.get_user_roulette_wins(g.current_user["id"]) if g.current_user else []
    roulette_csrf_token = session.setdefault("roulette_csrf_token", secrets.token_urlsafe(32)) if g.current_user else ""
    return render_template(
        "home.html",
        roulette_showcase=roulette_prizes[:8],
        roulette_latest_win=latest_wins[0] if latest_wins else None,
        roulette_wins=latest_wins,
        roulette_csrf_token=roulette_csrf_token,
    )


@app.post("/roulette/spin")
def roulette_spin():
    """Дозволяє одне безкоштовне віртуальне обертання на акаунт."""
    if g.current_user is None:
        flash("Створи акаунт, щоб крутити рулетку та зберігати виграші.", "error")
        return redirect(url_for("auth.register", next=url_for("home") + "#roulette"))

    if models.get_user_roulette_wins(g.current_user["id"], limit=1):
        flash("Ти вже використав обертання на цьому акаунті.", "error")
        return redirect(url_for("home") + "#roulette")

    submitted_token = request.form.get("csrf_token", "")
    expected_token = session.get("roulette_csrf_token", "")
    if not expected_token or not hmac.compare_digest(submitted_token, expected_token):
        flash("Сторінку рулетки оновлено. Спробуй натиснути ще раз.", "error")
        return redirect(url_for("home") + "#roulette")
    session.pop("roulette_csrf_token", None)

    prizes = [
        product for product in models.get_products()
        if product["image_url"] and float(product["price"]) <= 50
    ]
    if not prizes:
        flash("Зараз немає скінів для рулетки. Спробуй пізніше.", "error")
        return redirect(url_for("home") + "#roulette")

    prize = secrets.choice(prizes)
    win_id = models.create_roulette_win(g.current_user["id"], prize)
    if win_id is None:
        flash("Ти вже використав обертання на цьому акаунті.", "error")
        return redirect(url_for("home") + "#roulette")
    flash(f"Вітаємо! Твій скін: {prize['weapon']} | {prize['skin']} — ${float(prize['price']):.2f}.", "success")
    return redirect(url_for("home") + "#roulette")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/api-demo")
def api_demo():
    return render_template("api-demo.html")


@app.route("/health")
def health():
    """Перевіряє працездатність застосунку та підключення до SQLite."""
    try:
        models.get_db().execute("SELECT 1")
        return jsonify({"status": "healthy", "database": "connected"}), 200
    except sqlite3.Error as error:
        return jsonify({"status": "unhealthy", "error": str(error)}), 500


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=5000, debug=debug_mode, use_reloader=debug_mode)
