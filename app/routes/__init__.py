from app.routes.customers import customers_bp
from app.routes.inventory import inventory_bp
from app.routes.medicines import medicines_bp
from app.routes.orders import orders_bp
from app.routes.reports import reports_bp
from app.routes.search import search_bp
from app.routes.suppliers import suppliers_bp


def register_blueprints(app):
    """Attach all domain modules to the Flask app."""
    app.register_blueprint(customers_bp)
    app.register_blueprint(suppliers_bp)
    app.register_blueprint(medicines_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(search_bp)
