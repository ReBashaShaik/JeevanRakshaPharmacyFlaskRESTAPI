from flask import Flask
from flask_migrate import Migrate

from app.config import Config
from app.errors import register_error_handlers
from app.extensions import db
from app.routes import register_blueprints

migrate = Migrate()


def create_app(config_object=Config):
    """Create and configure the Flask application.

    The app factory pattern keeps the project scalable: tests, development,
    and production can each create the app with different configuration.
    """
    app = Flask(__name__)
    app.config.from_object(config_object)

    db.init_app(app)
    migrate.init_app(app, db)

    register_blueprints(app)
    register_error_handlers(app)

    @app.get("/health")
    def health_check():
        return {"status": "success", "data": {"service": "Jeevan Raksha Pharmacy API"}}

    return app
