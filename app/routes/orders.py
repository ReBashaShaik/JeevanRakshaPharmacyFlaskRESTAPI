from datetime import datetime
from decimal import Decimal

from flask import Blueprint, request

from app.errors import ApiError
from app.extensions import db
from app.models import Customer, Medicine, Order, OrderItem
from app.routes.common import (
    apply_sort,
    iso_datetime,
    money,
    paginated_response,
    pagination_args,
    parse_date,
    require_fields,
    require_json,
)

# Orders module:
# Handles the sale workflow. Creating an order validates stock, locks medicine
# rows, deducts quantities, stores price_at_order, and commits atomically.
# Cancelling an order restores stock in the same transaction.
orders_bp = Blueprint("orders", __name__, url_prefix="/api/orders")


def get_order_or_404(order_id):
    order = db.session.get(Order, order_id)
    if not order:
        raise ApiError("ORDER_NOT_FOUND", f"No order found with ID: {order_id}", 404)
    return order


def order_brief(order):
    return {
        "orderId": order.order_id,
        "orderDate": order.order_date.isoformat(),
        "customerName": order.customer.name,
        "orderTotal": money(order.order_total),
        "paymentMode": order.payment_mode,
    }


@orders_bp.post("")
def create_order():
    """POST /api/orders

    Place a new order. This is transaction-safe and prevents overselling stock.
    """
    payload = require_json()
    require_fields(payload, "customerId", "paymentMode", "items")
    customer = db.session.get(Customer, payload["customerId"])
    if not customer:
        raise ApiError("CUSTOMER_NOT_FOUND", f"No customer found with ID: {payload['customerId']}", 404)
    if not isinstance(payload["items"], list) or not payload["items"]:
        raise ApiError("VALIDATION_ERROR", "items must be a non-empty array.", 400)

    try:
        with db.session.begin_nested():
            order = Order(customer_id=customer.customer_id, payment_mode=payload["paymentMode"].strip())
            db.session.add(order)
            db.session.flush()

            order_total = Decimal("0.00")
            response_items = []
            for raw_item in payload["items"]:
                medicine_id = raw_item.get("medicineId")
                quantity = raw_item.get("quantity")
                if not isinstance(quantity, int) or quantity <= 0:
                    raise ApiError("VALIDATION_ERROR", "Each item quantity must be a positive integer.", 400)
                # Row lock protects stock from race conditions during concurrent orders.
                medicine = (
                    Medicine.query.filter(Medicine.medicine_id == medicine_id)
                    .with_for_update()
                    .first()
                )
                if not medicine:
                    raise ApiError("MEDICINE_NOT_FOUND", f"No medicine found with ID: {medicine_id}", 404)
                if medicine.stock_quantity < quantity:
                    raise ApiError(
                        "INSUFFICIENT_STOCK",
                        f"Requested {quantity} units of {medicine.name} but only {medicine.stock_quantity} in stock.",
                        409,
                    )
                medicine.stock_quantity -= quantity
                subtotal = medicine.price * quantity
                order_total += subtotal
                db.session.add(
                    OrderItem(
                        order_id=order.order_id,
                        medicine_id=medicine.medicine_id,
                        quantity=quantity,
                        price_at_order=medicine.price,
                        subtotal=subtotal,
                    )
                )
                response_items.append(
                    {
                        "medicineId": medicine.medicine_id,
                        "medicineName": medicine.name,
                        "quantity": quantity,
                        "priceAtOrder": money(medicine.price),
                        "subtotal": money(subtotal),
                    }
                )
            order.order_total = order_total
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        "status": "success",
        "message": "Order placed successfully",
        "data": {
            "orderId": order.order_id,
            "orderDate": order.order_date.isoformat(),
            "customerId": customer.customer_id,
            "paymentMode": order.payment_mode,
            "orderTotal": money(order.order_total),
            "items": response_items,
        },
    }, 201


@orders_bp.get("")
def list_orders():
    """GET /api/orders

    Admin order list with pagination, date filtering, and payment-mode filtering.
    """
    page, size, sort, order = pagination_args("order_date", {"order_id", "order_date", "order_total", "payment_mode"})
    query = Order.query.join(Customer)
    date_from = parse_date(request.args.get("from"), "from")
    date_to = parse_date(request.args.get("to"), "to")
    if date_from:
        query = query.filter(Order.order_date >= date_from)
    if date_to:
        query = query.filter(Order.order_date <= date_to)
    if request.args.get("paymentMode"):
        query = query.filter(Order.payment_mode == request.args["paymentMode"])
    query = apply_sort(query, Order, sort, order)
    return paginated_response(query, page, size, order_brief)


@orders_bp.get("/by-date-range")
def orders_by_date_range():
    """GET /api/orders/by-date-range

    Return orders and revenue for a calendar range, useful for sales reports.
    """
    date_from = parse_date(request.args.get("from"), "from")
    date_to = parse_date(request.args.get("to"), "to")
    query = Order.query.join(Customer)
    if date_from:
        query = query.filter(Order.order_date >= date_from)
    if date_to:
        query = query.filter(Order.order_date <= date_to)
    orders = query.order_by(Order.order_date.asc()).all()
    total_revenue = sum((order.order_total for order in orders), Decimal("0.00"))
    return {
        "status": "success",
        "period": {"from": date_from.isoformat() if date_from else None, "to": date_to.isoformat() if date_to else None},
        "totalOrders": len(orders),
        "totalRevenue": money(total_revenue),
        "data": [
            {
                "orderId": order.order_id,
                "orderDate": order.order_date.isoformat(),
                "customerName": order.customer.name,
                "orderTotal": money(order.order_total),
            }
            for order in orders
        ],
    }


@orders_bp.get("/by-payment-mode/<mode>")
def orders_by_payment_mode(mode):
    """GET /api/orders/by-payment-mode/{mode}

    Return orders and revenue for one payment mode such as UPI, Card, or Cash.
    """
    orders = Order.query.join(Customer).filter(Order.payment_mode == mode).order_by(Order.order_date.desc()).all()
    total_revenue = sum((order.order_total for order in orders), Decimal("0.00"))
    return {
        "status": "success",
        "paymentMode": mode,
        "totalOrders": len(orders),
        "totalRevenue": money(total_revenue),
        "data": [
            {
                "orderId": order.order_id,
                "orderDate": order.order_date.isoformat(),
                "customerName": order.customer.name,
                "orderTotal": money(order.order_total),
            }
            for order in orders
        ],
    }


@orders_bp.get("/<int:order_id>")
def order_detail(order_id):
    """GET /api/orders/{orderId}

    Return one order with customer and line-item details.
    """
    order = get_order_or_404(order_id)
    return {
        "status": "success",
        "data": {
            "orderId": order.order_id,
            "orderDate": order.order_date.isoformat(),
            "paymentMode": order.payment_mode,
            "customer": {
                "customerId": order.customer.customer_id,
                "name": order.customer.name,
                "phone": order.customer.phone,
                "city": order.customer.city,
            },
            "items": [
                {
                    "itemId": item.item_id,
                    "medicine": {
                        "medicineId": item.medicine.medicine_id,
                        "name": item.medicine.name,
                        "category": item.medicine.category,
                    },
                    "quantity": item.quantity,
                    "priceAtOrder": money(item.price_at_order),
                    "subtotal": money(item.subtotal),
                }
                for item in order.items
            ],
            "orderTotal": money(order.order_total),
        },
    }


@orders_bp.delete("/<int:order_id>")
def cancel_order(order_id):
    """DELETE /api/orders/{orderId}

    Cancel an order and restore all ordered quantities to inventory.
    """
    order = get_order_or_404(order_id)
    try:
        with db.session.begin_nested():
            for item in order.items:
                item.medicine.stock_quantity += item.quantity
            db.session.delete(order)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return {"status": "success", "message": f"Order {order_id} cancelled. Stock quantities restored."}


@orders_bp.get("/<int:order_id>/invoice")
def order_invoice(order_id):
    """GET /api/orders/{orderId}/invoice

    Return invoice-ready JSON for printing or frontend invoice display.
    """
    order = get_order_or_404(order_id)
    return {
        "status": "success",
        "invoice": {
            "invoiceNumber": f"JRP-INV-{order.order_id:05d}",
            "orderId": order.order_id,
            "orderDate": order.order_date.isoformat(),
            "paymentMode": order.payment_mode,
            "billedTo": {
                "name": order.customer.name,
                "phone": order.customer.phone,
                "city": order.customer.city,
            },
            "items": [
                {
                    "medicineName": item.medicine.name,
                    "qty": item.quantity,
                    "unitPrice": money(item.price_at_order),
                    "total": money(item.subtotal),
                }
                for item in order.items
            ],
            "subTotal": money(order.order_total),
            "gst": 0.0,
            "grandTotal": money(order.order_total),
            "generatedAt": iso_datetime(datetime.utcnow()),
        },
    }
