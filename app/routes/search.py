from flask import Blueprint, request

from app.errors import ApiError
from app.models import Medicine, Supplier
from app.routes.common import money

# Global Search module:
# Powers the frontend search bar by searching medicine names and supplier names
# with one endpoint. `type` can narrow the scope to medicines or suppliers.
search_bp = Blueprint("search", __name__, url_prefix="/api/search")


@search_bp.get("")
def global_search():
    """GET /api/search?q=dolo&type=all

    Return matching medicines and suppliers for the global search bar.
    """
    query = (request.args.get("q") or "").strip()
    search_type = (request.args.get("type") or "all").strip().lower()
    if not query:
        raise ApiError("VALIDATION_ERROR", "q query parameter is required.", 400)
    if search_type not in {"all", "medicines", "suppliers"}:
        raise ApiError("VALIDATION_ERROR", "type must be all, medicines, or suppliers.", 400)

    medicine_results = []
    supplier_results = []

    if search_type in {"all", "medicines"}:
        medicines = (
            Medicine.query.join(Supplier)
            .filter(Medicine.name.ilike(f"%{query}%"))
            .order_by(Medicine.name.asc())
            .limit(20)
            .all()
        )
        medicine_results = [
            {
                "medicineId": medicine.medicine_id,
                "name": medicine.name,
                "category": medicine.category,
                "price": money(medicine.price),
                "supplier": medicine.supplier.supplier_name,
            }
            for medicine in medicines
        ]

    if search_type in {"all", "suppliers"}:
        suppliers = (
            Supplier.query.filter(Supplier.supplier_name.ilike(f"%{query}%"))
            .order_by(Supplier.supplier_name.asc())
            .limit(20)
            .all()
        )
        supplier_results = [
            {
                "supplierId": supplier.supplier_id,
                "supplierName": supplier.supplier_name,
                "contactPerson": supplier.contact_person,
                "phone": supplier.phone,
            }
            for supplier in suppliers
        ]

    return {
        "status": "success",
        "query": query,
        "results": {
            "medicines": medicine_results,
            "suppliers": supplier_results,
            "totalHits": len(medicine_results) + len(supplier_results),
        },
    }
