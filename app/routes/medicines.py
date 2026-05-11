from flask import Blueprint, request

from app.errors import ApiError
from app.extensions import db
from app.models import InventoryRestockLog, Medicine, OrderItem, Supplier
from app.routes.common import (
    apply_sort,
    iso_date,
    money,
    paginated_response,
    pagination_args,
    parse_date,
    parse_decimal,
    parse_int,
    require_fields,
    require_json,
)

# Medicines module:
# Provides the medicine catalog CRUD APIs plus category, supplier, and
# price-range filters used by catalog and inventory screens.
medicines_bp = Blueprint("medicines", __name__, url_prefix="/api/medicines")


def medicine_list_item(medicine):
    return {
        "medicineId": medicine.medicine_id,
        "name": medicine.name,
        "category": medicine.category,
        "price": money(medicine.price),
        "stockQuantity": medicine.stock_quantity,
        "expiryDate": iso_date(medicine.expiry_date),
        "supplier": {
            "supplierId": medicine.supplier.supplier_id,
            "supplierName": medicine.supplier.supplier_name,
        },
        "inStock": medicine.in_stock,
    }


def get_medicine_or_404(medicine_id):
    medicine = db.session.get(Medicine, medicine_id)
    if not medicine:
        raise ApiError("MEDICINE_NOT_FOUND", f"No medicine found with ID: {medicine_id}", 404)
    return medicine


def validate_supplier(supplier_id):
    supplier = db.session.get(Supplier, supplier_id)
    if not supplier:
        raise ApiError("SUPPLIER_NOT_FOUND", f"No supplier found with ID: {supplier_id}", 404)
    return supplier


def medicine_payload():
    payload = require_json()
    require_fields(payload, "name", "category", "price", "stockQuantity", "expiryDate", "supplierId")
    price = parse_decimal(payload["price"], "price", minimum=0)
    stock_quantity = parse_int(payload["stockQuantity"], "stockQuantity", minimum=0)
    expiry_date = parse_date(payload["expiryDate"], "expiryDate")
    supplier_id = parse_int(payload["supplierId"], "supplierId", minimum=1)
    validate_supplier(supplier_id)
    return payload, price, stock_quantity, expiry_date, supplier_id


@medicines_bp.get("")
def list_medicines():
    """GET /api/medicines

    List medicines with pagination, sorting, category, supplier, and price filters.
    """
    page, size, sort, order = pagination_args(
        "medicine_id",
        {"medicine_id", "name", "category", "price", "stock_quantity", "expiry_date"},
    )
    query = Medicine.query.join(Supplier)
    if request.args.get("category"):
        query = query.filter(Medicine.category.ilike(f"%{request.args['category']}%"))
    supplier_id = parse_int(request.args.get("supplierId"), "supplierId", minimum=1)
    if supplier_id:
        query = query.filter(Medicine.supplier_id == supplier_id)
    min_price = parse_decimal(request.args.get("minPrice"), "minPrice", minimum=0)
    max_price = parse_decimal(request.args.get("maxPrice"), "maxPrice", minimum=0)
    if min_price is not None:
        query = query.filter(Medicine.price >= min_price)
    if max_price is not None:
        query = query.filter(Medicine.price <= max_price)
    query = apply_sort(query, Medicine, sort, order)
    return paginated_response(query, page, size, medicine_list_item)


@medicines_bp.get("/<int:medicine_id>")
def medicine_detail(medicine_id):
    """GET /api/medicines/{medicineId}

    Return full medicine details with supplier contact information.
    """
    medicine = get_medicine_or_404(medicine_id)
    data = medicine_list_item(medicine)
    data["supplier"] = {
        "supplierId": medicine.supplier.supplier_id,
        "supplierName": medicine.supplier.supplier_name,
        "contactPerson": medicine.supplier.contact_person,
        "phone": medicine.supplier.phone,
    }
    return {"status": "success", "data": data}


@medicines_bp.post("")
def create_medicine():
    """POST /api/medicines

    Add a new medicine to inventory after validating the supplier exists.
    """
    payload, price, stock_quantity, expiry_date, supplier_id = medicine_payload()
    medicine = Medicine(
        name=payload["name"].strip(),
        category=payload["category"].strip(),
        price=price,
        stock_quantity=stock_quantity,
        expiry_date=expiry_date,
        supplier_id=supplier_id,
    )
    db.session.add(medicine)
    db.session.commit()
    return {
        "status": "success",
        "message": "Medicine added to inventory successfully",
        "data": {
            "medicineId": medicine.medicine_id,
            "name": medicine.name,
            "category": medicine.category,
            "price": money(medicine.price),
            "stockQuantity": medicine.stock_quantity,
            "expiryDate": iso_date(medicine.expiry_date),
            "supplierId": medicine.supplier_id,
        },
    }, 201


@medicines_bp.put("/<int:medicine_id>")
def update_medicine(medicine_id):
    """PUT /api/medicines/{medicineId}

    Replace editable medicine details: name, category, price, stock, expiry, supplier.
    """
    medicine = get_medicine_or_404(medicine_id)
    payload, price, stock_quantity, expiry_date, supplier_id = medicine_payload()
    medicine.name = payload["name"].strip()
    medicine.category = payload["category"].strip()
    medicine.price = price
    medicine.stock_quantity = stock_quantity
    medicine.expiry_date = expiry_date
    medicine.supplier_id = supplier_id
    db.session.commit()
    return {
        "status": "success",
        "message": "Medicine updated successfully",
        "data": {
            "medicineId": medicine.medicine_id,
            "price": money(medicine.price),
            "stockQuantity": medicine.stock_quantity,
        },
    }


@medicines_bp.delete("/<int:medicine_id>")
def delete_medicine(medicine_id):
    """DELETE /api/medicines/{medicineId}

    Remove a medicine unless it is part of an order history record.
    """
    medicine = get_medicine_or_404(medicine_id)
    if OrderItem.query.filter_by(medicine_id=medicine_id).first():
        raise ApiError("MEDICINE_IN_ORDER", "Cannot delete medicine because it is part of existing orders.", 409)
    InventoryRestockLog.query.filter_by(medicine_id=medicine_id).delete()
    db.session.delete(medicine)
    db.session.commit()
    return {"status": "success", "message": f"Medicine with ID {medicine_id} removed from inventory"}


@medicines_bp.get("/by-category/<category>")
def by_category(category):
    """GET /api/medicines/by-category/{category}

    Return all medicines for a category page or category filter.
    """
    medicines = Medicine.query.join(Supplier).filter(Medicine.category == category).order_by(Medicine.name.asc()).all()
    return {
        "status": "success",
        "category": category,
        "count": len(medicines),
        "data": [
            {
                "medicineId": medicine.medicine_id,
                "name": medicine.name,
                "price": money(medicine.price),
                "supplier": medicine.supplier.supplier_name,
            }
            for medicine in medicines
        ],
    }


@medicines_bp.get("/by-supplier/<int:supplier_id>")
def by_supplier(supplier_id):
    """GET /api/medicines/by-supplier/{supplierId}

    Return all medicines provided by one supplier.
    """
    supplier = validate_supplier(supplier_id)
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
            }
            for medicine in medicines
        ],
    }


@medicines_bp.get("/price-range")
def price_range():
    """GET /api/medicines/price-range?min=30&max=150

    Return medicines whose price falls between min and max.
    """
    min_price = parse_decimal(request.args.get("min"), "min", minimum=0, default=0)
    max_price = parse_decimal(request.args.get("max"), "max", minimum=0)
    if max_price is None:
        raise ApiError("VALIDATION_ERROR", "max query parameter is required.", 400)
    medicines = (
        Medicine.query.filter(Medicine.price >= min_price, Medicine.price <= max_price)
        .order_by(Medicine.price.asc())
        .all()
    )
    return {
        "status": "success",
        "minPrice": money(min_price),
        "maxPrice": money(max_price),
        "count": len(medicines),
        "data": [
            {"medicineId": medicine.medicine_id, "name": medicine.name, "price": money(medicine.price)}
            for medicine in medicines
        ],
    }
