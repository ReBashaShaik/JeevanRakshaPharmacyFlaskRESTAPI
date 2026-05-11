from datetime import date, datetime
from decimal import Decimal
from math import ceil

from flask import request

from app.errors import ApiError


def money(value):
    """Convert Decimal values to JSON-friendly numbers."""
    return float(value or Decimal("0.00"))


def parse_int(value, field, minimum=None, default=None):
    """Parse and validate integer query/body values."""
    if value is None or value == "":
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ApiError("VALIDATION_ERROR", f"{field} must be a valid integer.", 400)
    if minimum is not None and parsed < minimum:
        raise ApiError("VALIDATION_ERROR", f"{field} must be at least {minimum}.", 400)
    return parsed


def parse_decimal(value, field, minimum=None, default=None):
    """Parse and validate decimal values such as medicine price."""
    if value is None or value == "":
        return default
    try:
        parsed = Decimal(str(value))
    except Exception as exc:
        raise ApiError("VALIDATION_ERROR", f"{field} must be a valid decimal number.", 400) from exc
    if minimum is not None and parsed < Decimal(str(minimum)):
        raise ApiError("VALIDATION_ERROR", f"{field} must be at least {minimum}.", 400)
    return parsed


def parse_date(value, field, default=None):
    """Parse dates accepted by the API in YYYY-MM-DD format."""
    if value is None or value == "":
        return default
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ApiError("VALIDATION_ERROR", f"{field} must be in YYYY-MM-DD format.", 400) from exc


def require_json():
    """Require a JSON object body for POST, PUT, and PATCH requests."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ApiError("VALIDATION_ERROR", "Request body must be a JSON object.", 400)
    return payload


def require_fields(payload, *fields):
    """Validate required fields and return frontend-friendly field errors."""
    errors = []
    for field in fields:
        if payload.get(field) in (None, ""):
            errors.append({"field": field, "issue": "is required"})
    if errors:
        raise ApiError("VALIDATION_ERROR", "Request body failed validation.", 400, errors)


def pagination_args(default_sort="id", allowed_sort=None):
    """Read standard page, size, sort, and order query parameters."""
    page = parse_int(request.args.get("page"), "page", minimum=0, default=0)
    size = parse_int(request.args.get("size"), "size", minimum=1, default=10)
    size = min(size, 100)
    sort = request.args.get("sort", default_sort)
    order = request.args.get("order", "asc").lower()
    if order not in ("asc", "desc"):
        raise ApiError("VALIDATION_ERROR", "order must be asc or desc.", 400)
    if allowed_sort and sort not in allowed_sort:
        raise ApiError("VALIDATION_ERROR", f"sort must be one of: {', '.join(allowed_sort)}.", 400)
    return page, size, sort, order


def apply_sort(query, model, sort, order, sort_map=None):
    """Apply a safe sort column and direction to a SQLAlchemy query."""
    column = sort_map.get(sort) if sort_map else getattr(model, sort, None)
    if column is None:
        return query
    return query.order_by(column.desc() if order == "desc" else column.asc())


def paginated_response(query, page, size, serializer, extra=None):
    """Return a consistent paginated response envelope for list APIs."""
    total = query.count()
    rows = query.offset(page * size).limit(size).all()
    payload = {
        "status": "success",
        "totalElements": total,
        "totalPages": ceil(total / size) if total else 0,
        "page": page,
        "size": size,
        "data": [serializer(row) for row in rows],
    }
    if extra:
        payload.update(extra)
    return payload


def iso_date(value):
    if isinstance(value, date):
        return value.isoformat()
    return value


def iso_datetime(value):
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    return value


def stock_status(quantity):
    """Classify stock level for inventory dashboards."""
    if quantity <= 10:
        return "CRITICAL"
    if quantity <= 50:
        return "LOW_STOCK"
    return "IN_STOCK"
