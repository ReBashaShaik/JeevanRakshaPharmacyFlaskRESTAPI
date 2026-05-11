from datetime import datetime

from flask import Blueprint, request

from app.errors import ApiError
from app.extensions import db
from app.models import InventoryRestockLog, Medicine
from app.routes.common import iso_date, iso_datetime, parse_int, require_fields, require_json, stock_status

# Inventory module:
# Provides stock overview, low-stock alerts, and restock updates. Restock uses
# PATCH because it changes only stock quantity and writes an audit log entry.
inventory_bp = Blueprint("inventory", __name__, url_prefix="/api/inventory")


def get_medicine_or_404(medicine_id):
    medicine = db.session.get(Medicine, medicine_id)
    if not medicine:
        raise ApiError("MEDICINE_NOT_FOUND", f"No medicine found with ID: {medicine_id}", 404)
    return medicine


@inventory_bp.get("")
def inventory_overview():
    """GET /api/inventory

    Return current stock and stock status for every medicine.
    """
    medicines = Medicine.query.order_by(Medicine.name.asc()).all()
    return {
        "status": "success",
        "data": [
            {
                "medicineId": medicine.medicine_id,
                "name": medicine.name,
                "stockQuantity": medicine.stock_quantity,
                "expiryDate": iso_date(medicine.expiry_date),
                "stockStatus": stock_status(medicine.stock_quantity),
            }
            for medicine in medicines
        ],
    }


@inventory_bp.get("/low-stock")
def low_stock():
    """GET /api/inventory/low-stock

    Return medicines at or below the threshold for restock alerts.
    """
    threshold = parse_int(request.args.get("threshold"), "threshold", minimum=0, default=50)
    medicines = (
        Medicine.query.filter(Medicine.stock_quantity <= threshold)
        .order_by(Medicine.stock_quantity.asc(), Medicine.name.asc())
        .all()
    )
    return {
        "status": "success",
        "threshold": threshold,
        "alertCount": len(medicines),
        "data": [
            {
                "medicineId": medicine.medicine_id,
                "name": medicine.name,
                "category": medicine.category,
                "stockQuantity": medicine.stock_quantity,
                "supplierName": medicine.supplier.supplier_name,
                "supplierPhone": medicine.supplier.phone,
                "message": "Stock below threshold. Reorder recommended.",
            }
            for medicine in medicines
        ],
    }


@inventory_bp.patch("/<int:medicine_id>/restock")
def restock(medicine_id):
    """PATCH /api/inventory/{medicineId}/restock

    Add stock quantity after a shipment and store a restock audit record.
    """
    medicine = get_medicine_or_404(medicine_id)
    payload = require_json()
    require_fields(payload, "additionalQuantity", "reason")
    additional_quantity = parse_int(payload["additionalQuantity"], "additionalQuantity", minimum=1)
    previous_stock = medicine.stock_quantity
    medicine.stock_quantity += additional_quantity
    log = InventoryRestockLog(
        medicine_id=medicine.medicine_id,
        previous_stock=previous_stock,
        additional_quantity=additional_quantity,
        new_stock=medicine.stock_quantity,
        reason=payload["reason"].strip(),
    )
    db.session.add(log)
    db.session.commit()
    return {
        "status": "success",
        "message": f"Stock updated for {medicine.name}",
        "data": {
            "medicineId": medicine.medicine_id,
            "previousStock": previous_stock,
            "additionalQuantity": additional_quantity,
            "newStock": medicine.stock_quantity,
            "updatedAt": iso_datetime(datetime.utcnow()),
        },
    }
