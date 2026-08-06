import os
from functools import wraps
from flask import Flask, redirect, render_template, session, url_for
from flask_cors import CORS
from routes.buses import buses_bp
from routes.detect import detect_bp
from routes.logs import logs_bp
from routes.reports import reports_bp
from routes.auth import auth_bp
from database.db import init_db

app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["MONGO_URI"] = os.environ.get("MONGO_URI", "mongodb://localhost:27017/bus_management")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change_me_to_a_strong_secret")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

CORS(app, supports_credentials=True)
init_db(app)

app.register_blueprint(auth_bp, url_prefix="/auth")
app.register_blueprint(buses_bp, url_prefix="/api")
app.register_blueprint(detect_bp, url_prefix="/api")
app.register_blueprint(logs_bp, url_prefix="/api")
app.register_blueprint(reports_bp, url_prefix="/api")


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect(url_for("login_page"))
        return func(*args, **kwargs)
    return wrapper


@app.route("/")
def index():
    return redirect(url_for("login_page"))


@app.route("/login")
def login_page():
    return render_template("login.html")


@app.route("/dashboard")
@login_required
def dashboard_page():
    return render_template("dashboard.html")


@app.route("/detect-live")
@login_required
def detect_page():
    return render_template("detect.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
