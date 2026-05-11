from sqlalchemy import func

from flask import Blueprint

from app.errors import ApiError
from app.extensions import db
from app.models import Medicine, Supplier
from app.routes.common import money, require_fields, require_json

# Suppliers module:
# Manages distributors, supplier profiles, medicines supplied by each
# distributor, and deletion protection when medicines are linked.
suppliers_bp = Blueprint("suppliers", __name__, url_prefix="/api/suppliers")


def supplier_brief(supplier, total_medicines=0):
    return {
        "supplierId": supplier.supplier_id,
        "supplierName": supplier.supplier_name,
        "contactPerson": supplier.contact_person,
        "totalMedicines": total_medicines,
    }


def get_supplier_or_404(supplier_id):
    supplier = db.session.get(Supplier, supplier_id)
    if not supplier:
        raise ApiError("SUPPLIER_NOT_FOUND", f"No supplier found with ID: {supplier_id}", 404)
    return supplier


@suppliers_bp.get("")
def list_suppliers():
    """GET /api/suppliers

    List suppliers with their medicine counts for admin/supplier pages.
    """
    rows = (
        db.session.query(Supplier, func.count(Medicine.medicine_id).label("total_medicines"))
        .outerjoin(Medicine)
        .group_by(Supplier.supplier_id)
        .order_by(Supplier.supplier_name.asc())
        .all()
    )
    return {
        "status": "success",
        "count": len(rows),
        "data": [supplier_brief(supplier, total) for supplier, total in rows],
    }


@suppliers_bp.get("/<int:supplier_id>")
def supplier_profile(supplier_id):
    """GET /api/suppliers/{supplierId}

    Return supplier details, average medicine price, and medicine list.
    """
    supplier = get_supplier_or_404(supplier_id)
    avg_price = (
        db.session.query(func.avg(Medicine.price))
        .filter(Medicine.supplier_id == supplier_id)
        .scalar()
    )
    return {
        "status": "success",
        "data": {
            "supplierId": supplier.supplier_id,
            "supplierName": supplier.supplier_name,
            "contactPerson": supplier.contact_person,
            "phone": supplier.phone,
            "averageMedicinePrice": money(avg_price),
            "medicines": [
                {
                    "medicineId": medicine.medicine_id,
                    "name": medicine.name,
                    "category": medicine.category,
                    "price": money(medicine.price),
                }
                for medicine in supplier.medicines
            ],
        },
    }


@suppliers_bp.post("")
def create_supplier():
    """POST /api/suppliers

    Register a new supplier/distributor.
    """
    payload = require_json()
    require_fields(payload, "supplierName", "contactPerson", "phone")
    supplier = Supplier(
        supplier_name=payload["supplierName"].strip(),
        contact_person=payload["contactPerson"].strip(),
        phone=payload["phone"].strip(),
    )
    db.session.add(supplier)
    db.session.commit()
    return {
        "status": "success",
        "message": "Supplier registered successfully",
        "data": {"supplierId": supplier.supplier_id, "supplierName": supplier.supplier_name},
    }, 201


@suppliers_bp.put("/<int:supplier_id>")
def update_supplier(supplier_id):
    """PUT /api/suppliers/{supplierId}

    Update supplier name, contact person, and phone number.
    """
    supplier = get_supplier_or_404(supplier_id)
    payload = require_json()
    require_fields(payload, "supplierName", "contactPerson", "phone")
    supplier.supplier_name = payload["supplierName"].strip()
    supplier.contact_person = payload["contactPerson"].strip()
    supplier.phone = payload["phone"].strip()
    db.session.commit()
    return {"status": "success", "message": "Supplier updated", "data": {"supplierId": supplier.supplier_id}}


@suppliers_bp.delete("/<int:supplier_id>")
def delete_supplier(supplier_id):
    """DELETE /api/suppliers/{supplierId}

    Delete a supplier only when no medicines are linked to it.
    """
    supplier = get_supplier_or_404(supplier_id)
    if Medicine.query.filter_by(supplier_id=supplier_id).first():
        raise ApiError(
            "SUPPLIER_HAS_MEDICINES",
            "Cannot delete supplier with existing medicines. Reassign medicines first.",
            409,
        )
    db.session.delete(supplier)
    db.session.commit()
    return {"status": "success", "message": f"Supplier with ID {supplier_id} deleted successfully"}


@suppliers_bp.get("/<int:supplier_id>/medicines")
def supplier_medicines(supplier_id):
    """GET /api/suppliers/{supplierId}/medicines

    Return all medicines supplied by the selected supplier.
    """
    supplier = get_supplier_or_404(supplier_id)
    medicines = Medicine.query.filter_by(supplier_id=supplier_id).order_by(Medicine.name.asc()).all()
    return {
        "status": "success",
        "supplierId": supplier.supplier_id,
        "supplierName": supplier.supplier_name,
        "count": len(medicines),
        "data": [
            {
                "medicineId": medicine.medicine_id,
                "name": medicine.name,
                "category": medicine.category,
                "price": money(medicine.price),
                "stockQuantity": medicine.stock_quantity,
            }
            for medicine in medicines
        ],
    }
