import os
from pathlib import Path
from flask import Flask, jsonify, request, render_template, redirect, url_for, session
from flask_wtf.csrf import CSRFProtect, generate_csrf
from werkzeug.exceptions import RequestEntityTooLarge
from config import Config
from database.db import db
from routes.main_routes import main_bp
from routes.before_routes import before_bp
from routes.after_routes import after_bp
from routes.graph_routes import graph_bp
from routes.auth_routes import auth_bp
from routes.pattern_routes import patterns_bp

csrf = CSRFProtect()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["REPORT_FOLDER"]).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    csrf.init_app(app)
    app.register_blueprint(main_bp)
    app.register_blueprint(before_bp)
    app.register_blueprint(after_bp)
    app.register_blueprint(graph_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(patterns_bp)

    @app.before_request
    def require_workspace_login():
        if not app.config.get("AUTH_REQUIRED", True):
            return None
        allowed = {"main.landing", "auth.login", "auth.register", "auth.logout"}
        endpoint = request.endpoint
        if endpoint is None or endpoint in allowed or endpoint == "static":
            return None
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Sign in to access the TRUSTNET AI workspace."}), 401
            return redirect(url_for("auth.login", next=request.full_path))
        return None

    @app.context_processor
    def inject_csrf_token():
        return {
            "csrf_token": generate_csrf,
            "current_user_name": session.get("user_name"),
            "current_user_email": session.get("user_email"),
        }

    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "The requested record or endpoint was not found."}), 404
        return render_template("404.html"), 404

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(error):
        return jsonify({"error": "The upload is too large. Maximum request size is 10 MB."}), 413

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(self), geolocation=()" if request.endpoint in {"after.after_fraud", "after.incident_details"} else "camera=(), microphone=(), geolocation=()")
        if request.path.startswith("/api/incidents/") or request.path.startswith("/incidents/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(400)
    def bad_request(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Request rejected. Check the CSRF token and submitted values."}), 400
        return "Bad request. Refresh the page and try again.", 400

    with app.app_context():
        db.create_all()
        if not app.testing and not os.getenv("DATABASE_URL") and not test_config:
            from seed_demo_data import initialize_demo
            initialize_demo()
    return app


app = create_app({"SKIP_AUTO_SEED": True} if os.environ.get("TRUSTNET_SEED_CLI") == "1" else None)

if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG", "0") == "1")
