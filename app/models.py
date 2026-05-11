from datetime import date, datetime
from decimal import Decimal

from app.extensions import db


class TimestampMixin:
    """Reusable created/updated timestamp columns for master tables."""

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class Customer(TimestampMixin, db.Model):
    """Patient/buyer profile. Phone is unique and used to avoid duplicates."""

    __tablename__ = "customers"

    customer_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False, unique=True, index=True)
    city = db.Column(db.String(80), nullable=False, index=True)

    orders = db.relationship("Order", back_populates="customer", cascade="save-update")


class Supplier(TimestampMixin, db.Model):
    """Medicine distributor profile used by supplier and medicine modules."""

    __tablename__ = "suppliers"

    supplier_id = db.Column(db.Integer, primary_key=True)
    supplier_name = db.Column(db.String(160), nullable=False, index=True)
    contact_person = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False)

    medicines = db.relationship("Medicine", back_populates="supplier", cascade="save-update")


class Medicine(TimestampMixin, db.Model):
    """Inventory catalog item with price, stock, expiry, and supplier link."""

    __tablename__ = "medicines"

    medicine_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False, index=True)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    stock_quantity = db.Column(db.Integer, nullable=False, default=0)
    expiry_date = db.Column(db.Date, nullable=False, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.supplier_id"), nullable=False, index=True)

    supplier = db.relationship("Supplier", back_populates="medicines")
    order_items = db.relationship("OrderItem", back_populates="medicine", cascade="save-update")

    @property
    def in_stock(self):
        return self.stock_quantity > 0 and self.expiry_date >= date.today()


class Order(TimestampMixin, db.Model):
    """Customer purchase header. Total is stored for historical reporting."""

    __tablename__ = "orders"

    order_id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.customer_id"), nullable=False, index=True)
    order_date = db.Column(db.Date, default=date.today, nullable=False, index=True)
    payment_mode = db.Column(db.String(30), nullable=False, index=True)
    order_total = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))

    customer = db.relationship("Customer", back_populates="orders")
    items = db.relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")


class OrderItem(db.Model):
    """Line item snapshot. price_at_order preserves the sale-time medicine price."""

    __tablename__ = "order_items"

    item_id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.order_id"), nullable=False, index=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicines.medicine_id"), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False)
    price_at_order = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False)

    order = db.relationship("Order", back_populates="items")
    medicine = db.relationship("Medicine", back_populates="order_items")


class InventoryRestockLog(db.Model):
    """Audit trail for PATCH /api/inventory/{medicineId}/restock."""

    __tablename__ = "inventory_restock_logs"

    restock_id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicines.medicine_id"), nullable=False, index=True)
    previous_stock = db.Column(db.Integer, nullable=False)
    additional_quantity = db.Column(db.Integer, nullable=False)
    new_stock = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    medicine = db.relationship("Medicine")
