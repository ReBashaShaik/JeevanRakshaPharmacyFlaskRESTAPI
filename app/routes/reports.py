from datetime import date
from decimal import Decimal

from flask import Blueprint, request
from sqlalchemy import func

from app.extensions import db
from app.models import Customer, Medicine, Order, OrderItem, Supplier
from app.routes.common import iso_date, money, parse_date, parse_int

# Reports module:
# Read-only analytics endpoints for dashboard cards, revenue charts,
# bestsellers, VIP customers, expiry audits, and inventory audit reports.
reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


def date_filtered_orders():
    date_from = parse_date(request.args.get("from"), "from")
    date_to = parse_date(request.args.get("to"), "to")
    query = Order.query
    if date_from:
        query = query.filter(Order.order_date >= date_from)
    if date_to:
        query = query.filter(Order.order_date <= date_to)
    return query, date_from, date_to


@reports_bp.get("/revenue")
def revenue():
    """GET /api/reports/revenue

    Return total orders, total revenue, and average order value for a date range.
    """
    query, date_from, date_to = date_filtered_orders()
    total_orders = query.count()
    total_revenue = query.with_entities(func.coalesce(func.sum(Order.order_total), 0)).scalar()
    average = Decimal(str(total_revenue or 0)) / total_orders if total_orders else Decimal("0.00")
    return {
        "status": "success",
        "period": {"from": iso_date(date_from), "to": iso_date(date_to)},
        "totalOrders": total_orders,
        "totalRevenue": money(total_revenue),
        "averageOrderValue": money(average),
    }


@reports_bp.get("/revenue-by-payment-mode")
def revenue_by_payment_mode():
    """GET /api/reports/revenue-by-payment-mode

    Return revenue grouped by payment mode for finance dashboards.
    """
    base_query, _, _ = date_filtered_orders()
    rows = (
        base_query.with_entities(
            Order.payment_mode,
            func.count(Order.order_id).label("total_orders"),
            func.coalesce(func.sum(Order.order_total), 0).label("total_revenue"),
            func.coalesce(func.avg(Order.order_total), 0).label("avg_order_value"),
        )
        .group_by(Order.payment_mode)
        .order_by(func.sum(Order.order_total).desc())
        .all()
    )
    grand_total = sum((row.total_revenue for row in rows), Decimal("0.00"))
    return {
        "status": "success",
        "data": [
            {
                "paymentMode": row.payment_mode,
                "totalOrders": row.total_orders,
                "totalRevenue": money(row.total_revenue),
                "avgOrderValue": money(row.avg_order_value),
            }
            for row in rows
        ],
        "grandTotal": money(grand_total),
    }


@reports_bp.get("/bestsellers")
def bestsellers():
    """GET /api/reports/bestsellers

    Return medicines ranked by total quantity sold.
    """
    limit = parse_int(request.args.get("limit"), "limit", minimum=1, default=10)
    query, date_from, date_to = date_filtered_orders()
    order_ids = query.with_entities(Order.order_id).scalar_subquery()
    rows = (
        db.session.query(
            Medicine.medicine_id,
            Medicine.name,
            Medicine.category,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("total_quantity_sold"),
            func.coalesce(func.sum(OrderItem.subtotal), 0).label("total_revenue"),
        )
        .join(OrderItem, OrderItem.medicine_id == Medicine.medicine_id)
        .filter(OrderItem.order_id.in_(order_ids))
        .group_by(Medicine.medicine_id)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(limit)
        .all()
    )
    return {
        "status": "success",
        "period": {"from": iso_date(date_from), "to": iso_date(date_to)},
        "data": [
            {
                "medicineId": row.medicine_id,
                "name": row.name,
                "category": row.category,
                "totalQuantitySold": int(row.total_quantity_sold),
                "totalRevenue": money(row.total_revenue),
            }
            for row in rows
        ],
    }


@reports_bp.get("/customer-with-most-orders")
def customer_with_most_orders():
    """GET /api/reports/customer-with-most-orders

    Return the customer with the highest order count for VIP identification.
    """
    row = (
        db.session.query(
            Customer,
            func.count(Order.order_id).label("total_orders"),
            func.coalesce(func.sum(Order.order_total), 0).label("total_spent"),
        )
        .join(Order, Order.customer_id == Customer.customer_id)
        .group_by(Customer.customer_id)
        .order_by(func.count(Order.order_id).desc(), func.sum(Order.order_total).desc())
        .first()
    )
    if not row:
        return {"status": "success", "data": None}
    customer, total_orders, total_spent = row
    return {
        "status": "success",
        "data": {
            "customerId": customer.customer_id,
            "name": customer.name,
            "phone": customer.phone,
            "city": customer.city,
            "totalOrders": total_orders,
            "totalAmountSpent": money(total_spent),
        },
    }


@reports_bp.get("/expired-medicines")
def expired_medicines():
    """GET /api/reports/expired-medicines

    Return expired medicines with estimated loss for compliance audits.
    """
    today = date.today()
    medicines = (
        Medicine.query.join(Supplier)
        .filter(Medicine.expiry_date < today)
        .order_by(Medicine.expiry_date.asc())
        .all()
    )
    return {
        "status": "success",
        "auditDate": today.isoformat(),
        "totalExpired": len(medicines),
        "data": [
            {
                "medicineId": medicine.medicine_id,
                "name": medicine.name,
                "category": medicine.category,
                "expiryDate": medicine.expiry_date.isoformat(),
                "daysSinceExpiry": (today - medicine.expiry_date).days,
                "stockQuantity": medicine.stock_quantity,
                "estimatedLoss": money(medicine.price * medicine.stock_quantity),
                "supplierName": medicine.supplier.supplier_name,
            }
            for medicine in medicines
        ],
    }


@reports_bp.get("/inventory-audit")
def inventory_audit():
    """GET /api/reports/inventory-audit

    Return low-stock medicines with supplier contact information.
    """
    threshold = parse_int(request.args.get("threshold"), "threshold", minimum=0, default=50)
    medicines = (
        Medicine.query.join(Supplier)
        .filter(Medicine.stock_quantity <= threshold)
        .order_by(Medicine.stock_quantity.asc())
        .all()
    )
    return {
        "status": "success",
        "threshold": threshold,
        "totalLowStockItems": len(medicines),
        "data": [
            {
                "medicineId": medicine.medicine_id,
                "medicineName": medicine.name,
                "stockQuantity": medicine.stock_quantity,
                "expiryDate": medicine.expiry_date.isoformat(),
                "supplierName": medicine.supplier.supplier_name,
                "supplierPhone": medicine.supplier.phone,
                "contactPerson": medicine.supplier.contact_person,
            }
            for medicine in medicines
        ],
    }
