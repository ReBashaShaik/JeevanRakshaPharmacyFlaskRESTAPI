from sqlalchemy import func

from flask import Blueprint, request

from app.errors import ApiError
from app.extensions import db
from app.models import Customer, Order, OrderItem
from app.routes.common import (
    apply_sort,
    money,
    paginated_response,
    pagination_args,
    parse_int,
    require_fields,
    require_json,
)

# Customers module:
# Handles customer registration, profile updates, customer order history,
# top-spender analytics, duplicate phone validation, and safe deletion.
customers_bp = Blueprint("customers", __name__, url_prefix="/api/customers")


def customer_summary(customer):
    return {
        "customerId": customer.customer_id,
        "name": customer.name,
        "phone": customer.phone,
        "city": customer.city,
    }


def get_customer_or_404(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        raise ApiError("CUSTOMER_NOT_FOUND", f"No customer found with ID: {customer_id}", 404)
    return customer


@customers_bp.get("")
def list_customers():
    """GET /api/customers

    List customers for the frontend customer table. Supports pagination,
    sorting, and optional city filtering.
    """
    page, size, sort, order = pagination_args(
        "customer_id",
        {"customer_id", "name", "phone", "city"},
    )
    query = Customer.query
    if request.args.get("city"):
        query = query.filter(Customer.city.ilike(f"%{request.args['city']}%"))
    query = apply_sort(query, Customer, sort, order)
    return paginated_response(query, page, size, customer_summary)


@customers_bp.get("/top-spenders")
def top_spenders():
    """GET /api/customers/top-spenders

    Return customers ranked by total order value for loyalty dashboards.
    """
    limit = parse_int(request.args.get("limit"), "limit", minimum=1, default=5)
    rows = (
        db.session.query(
            Customer.customer_id,
            Customer.name,
            Customer.city,
            func.coalesce(func.sum(Order.order_total), 0).label("total_spent"),
            func.count(Order.order_id).label("total_orders"),
        )
        .join(Order, Order.customer_id == Customer.customer_id)
        .group_by(Customer.customer_id)
        .order_by(func.sum(Order.order_total).desc())
        .limit(limit)
        .all()
    )
    return {
        "status": "success",
        "data": [
            {
                "customerId": row.customer_id,
                "name": row.name,
                "city": row.city,
                "totalAmountSpent": money(row.total_spent),
                "totalOrders": row.total_orders,
            }
            for row in rows
        ],
    }


@customers_bp.get("/<int:customer_id>")
def customer_profile(customer_id):
    """GET /api/customers/{customerId}

    Return one customer profile with order count and total amount spent.
    """
    customer = get_customer_or_404(customer_id)
    total_orders = Order.query.filter_by(customer_id=customer_id).count()
    total_spent = (
        db.session.query(func.coalesce(func.sum(Order.order_total), 0))
        .filter(Order.customer_id == customer_id)
        .scalar()
    )
    data = customer_summary(customer)
    data.update({"totalOrders": total_orders, "totalAmountSpent": money(total_spent)})
    return {"status": "success", "data": data}


@customers_bp.post("")
def create_customer():
    """POST /api/customers

    Register a new customer. Phone number must be unique.
    """
    payload = require_json()
    require_fields(payload, "name", "phone", "city")
    if Customer.query.filter_by(phone=payload["phone"]).first():
        raise ApiError("DUPLICATE_PHONE", "Customer phone number already registered", 409)
    customer = Customer(
        name=payload["name"].strip(),
        phone=payload["phone"].strip(),
        city=payload["city"].strip(),
    )
    db.session.add(customer)
    db.session.commit()
    return {
        "status": "success",
        "message": "Customer registered successfully",
        "data": customer_summary(customer),
    }, 201


@customers_bp.put("/<int:customer_id>")
def update_customer(customer_id):
    """PUT /api/customers/{customerId}

    Update customer name, phone, and city with duplicate phone protection.
    """
    customer = get_customer_or_404(customer_id)
    payload = require_json()
    require_fields(payload, "name", "phone", "city")
    duplicate = Customer.query.filter(Customer.phone == payload["phone"], Customer.customer_id != customer_id).first()
    if duplicate:
        raise ApiError("DUPLICATE_PHONE", "Customer phone number already registered", 409)
    customer.name = payload["name"].strip()
    customer.phone = payload["phone"].strip()
    customer.city = payload["city"].strip()
    db.session.commit()
    return {
        "status": "success",
        "message": "Customer profile updated",
        "data": {"customerId": customer.customer_id, "city": customer.city},
    }


@customers_bp.delete("/<int:customer_id>")
def delete_customer(customer_id):
    """DELETE /api/customers/{customerId}

    Delete a customer only when no orders are linked to that customer.
    """
    customer = get_customer_or_404(customer_id)
    if Order.query.filter_by(customer_id=customer_id).first():
        raise ApiError(
            "CUSTOMER_HAS_ORDERS",
            "Cannot delete customer with existing orders. Cancel orders first.",
            409,
        )
    db.session.delete(customer)
    db.session.commit()
    return {"status": "success", "message": f"Customer with ID {customer_id} deleted successfully"}


@customers_bp.get("/<int:customer_id>/orders")
def customer_orders(customer_id):
    """GET /api/customers/{customerId}/orders

    Return customer order history with line items for a "My Orders" page.
    """
    customer = get_customer_or_404(customer_id)
    limit = parse_int(request.args.get("limit"), "limit", minimum=1, default=5)
    orders = (
        Order.query.filter_by(customer_id=customer_id)
        .order_by(Order.order_date.desc(), Order.order_id.desc())
        .limit(limit)
        .all()
    )
    return {
        "status": "success",
        "customerId": customer.customer_id,
        "customerName": customer.name,
        "totalOrders": Order.query.filter_by(customer_id=customer_id).count(),
        "data": [
            {
                "orderId": order.order_id,
                "orderDate": order.order_date.isoformat(),
                "orderTotal": money(order.order_total),
                "paymentMode": order.payment_mode,
                "items": [
                    {
                        "medicineId": item.medicine_id,
                        "medicineName": item.medicine.name,
                        "quantity": item.quantity,
                        "subtotal": money(item.subtotal),
                    }
                    for item in order.items
                ],
            }
            for order in orders
        ],
    }
