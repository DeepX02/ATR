"""Flask application factory."""

from flask import Flask, jsonify, render_template, request
from flask_wtf.csrf import CSRFError

from .config import BASE_DIR, Config
from .extensions import csrf, db, migrate


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "frontend" / "templates"),
        static_folder=str(BASE_DIR / "frontend"),
        static_url_path="/static",
    )
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # Register models so Flask-Migrate can see every table.
    from . import models  # noqa: F401  (import side effect)

    from .utils.auth import dashboard_url, load_logged_in_user
    from .utils.time import format_utc

    app.before_request(load_logged_in_user)
    app.add_template_filter(format_utc, "utc")

    @app.context_processor
    def inject_template_globals():
        return {"dashboard_url": dashboard_url()}

    from .routes.auth import auth_bp
    from .routes.pages import pages_bp
    from .routes.tickets import tickets_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(tickets_bp)

    from .cli import register_cli

    register_cli(app)

    @app.get("/healthz")
    def healthz():
        """Database-aware health check used during setup verification."""
        from sqlalchemy import text

        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "connected"})

    # ------------------------------------------------------------- errors
    @app.errorhandler(CSRFError)
    def handle_csrf_error(exc):
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": {
                            "code": "csrf_error",
                            "message": exc.description,
                        },
                    }
                ),
                400,
            )
        return render_template("errors/400.html", message=exc.description), 400

    @app.errorhandler(404)
    def handle_not_found(_exc):
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": {
                            "code": "not_found",
                            "message": "Resource not found.",
                        },
                    }
                ),
                404,
            )
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def handle_server_error(_exc):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": {
                            "code": "server_error",
                            "message": "An unexpected error occurred.",
                        },
                    }
                ),
                500,
            )
        return render_template("errors/500.html"), 500

    return app
