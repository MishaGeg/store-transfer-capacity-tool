import os
from datetime import timedelta

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, request, session
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix

from capacities import capacities_bp
from extensions import limiter
from models import User, db
from stock_snapshot import stock_snapshot_bp
from stores import stores_bp
from transfers import transfers_bp
from user import auth_bp

load_dotenv()

app = Flask(__name__)
if os.environ.get("TRUST_CADDY") == "1":
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"hide_parameters": True, "pool_pre_ping": True}
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("APP_ENV") == "production"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=1)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["RATELIMIT_STORAGE_URI"] = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
if app.config["RATELIMIT_STORAGE_URI"].startswith(("redis://", "rediss://")):
    app.config["RATELIMIT_STORAGE_OPTIONS"] = {
        "socket_connect_timeout": 1,
        "socket_timeout": 1,
    }

csrf = CSRFProtect(app)
migrate = Migrate(app, db)
login_manager = LoginManager(app)

db.init_app(app)
limiter.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    if user is None or session.get("password_fingerprint") != user.password_fingerprint():
        return None
    return user

@login_manager.unauthorized_handler
def unauthorized():

    if request.accept_mimetypes.best_match(["application/json", "text/html"]) == "text/html":
        return redirect("/login")
    return jsonify({"error": "გთხოვთ შეხვიდეთ სისტემაში"}), 401

@app.after_request
def add_security_headers(response):
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

@app.errorhandler(413)
def too_large(error):
    return jsonify({"error": "ფაილის ზომა აჭარბებს ლიმიტს"}), 413

@app.errorhandler(CSRFError)
def handle_csrf_error(error):
    return {
        "error": "Security check failed. Reload the page and try again."
    }, 400

@app.errorhandler(429)
def too_many_requests(error):
    return {
        "error": "Too many login attempts. Please wait a minute and try again."
    }, 429

@app.errorhandler(500)
def internal_error(error):
    return {
        "error": "Something went wrong on the server. Please try again."
    }, 500

app.register_blueprint(transfers_bp)
app.register_blueprint(capacities_bp)
app.register_blueprint(stock_snapshot_bp)
app.register_blueprint(stores_bp)
app.register_blueprint(auth_bp)


@app.route("/")
def home():
    return redirect("/login")


@app.get("/ready")
def readiness():
    try:
        with db.engine.connect() as connection:
            connection.execute(text("SELECT 1 FROM users LIMIT 1"))
    except SQLAlchemyError:
        app.logger.warning("Readiness database check failed")
        return jsonify({"status": "unavailable"}), 503

    if not limiter.storage.check():
        app.logger.warning("Readiness rate-limit storage check failed")
        return jsonify({"status": "unavailable"}), 503

    return jsonify({"status": "ready"}), 200


if __name__ == "__main__":
    app.run()
