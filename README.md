# Jeevan Raksha Pharmacy REST API

Complete Flask backend for the Jeevan Raksha Pharmacy REST API specification.
This project is backend-only. React or any other frontend can consume these APIs
over HTTP from `http://localhost:8080`.

## What This Project Covers

- Customers Module
- Suppliers Module
- Medicines Module
- Orders Module
- Inventory Module
- Reports & Analytics
- Global Search Functionality

## Backend Features

- REST API development with Flask blueprints
- MySQL integration using SQLAlchemy and PyMySQL
- Database migrations using Flask-Migrate
- Clean module-wise project structure
- Request validation and consistent error handling
- Pagination, sorting, and filtering
- Transaction-safe order placement and cancellation
- Stock deduction, stock restore, and restock audit logging
- Reports and analytics endpoints for dashboard use
- Global search endpoint for frontend search bars

## Tech Stack

- Python 3.12
- Flask 3
- Flask-SQLAlchemy
- Flask-Migrate
- MySQL
- PyMySQL
- python-dotenv
- cryptography for MySQL authentication support

## Project Structure

```text
.
├── app/
│   ├── __init__.py          # Flask app factory and extension setup
│   ├── config.py            # Environment-based app/database config
│   ├── errors.py            # Global API error handling
│   ├── extensions.py        # Shared SQLAlchemy instance
│   ├── models.py            # Database table models
│   └── routes/
│       ├── __init__.py      # Blueprint registration
│       ├── common.py        # Shared validation, pagination, formatting helpers
│       ├── customers.py     # Customer APIs
│       ├── suppliers.py     # Supplier APIs
│       ├── medicines.py     # Medicine catalog APIs
│       ├── orders.py        # Order placement, history, invoice APIs
│       ├── inventory.py     # Stock overview and restock APIs
│       ├── reports.py       # Analytics/reporting APIs
│       └── search.py        # Global search API
├── database/
│   └── seed.sql             # Sample data for local testing
├── migrations/              # Flask-Migrate generated database migrations
├── .env.example             # Example environment configuration
├── requirements.txt         # Python dependencies
└── run.py                   # Local server entry point
```

## Setup On A New System

Open the project folder in VS Code, then open a terminal inside the project.

### 1. Create Virtual Environment

```powershell
python -m venv venv
```

### 2. Activate Virtual Environment

PowerShell:

```powershell
.\venv\Scripts\activate
```

CMD:

```cmd
venv\Scripts\activate
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Create `.env`

Copy `.env.example` to `.env`.

PowerShell:

```powershell
Copy-Item .env.example .env
```

Then update `DATABASE_URL` inside `.env`.

Example:

```env
FLASK_APP=run.py
FLASK_DEBUG=1
SECRET_KEY=change-me
DATABASE_URL=mysql+pymysql://root:Jani%40249@localhost:3306/jeevan_raksha_pharmacy
```

Important: if the MySQL password contains `@`, use `%40`.

Example:

```text
Password: Jani@249
Use in URL: Jani%40249
```

Common URL encodings:

```text
@  -> %40
#  -> %23
%  -> %25
/  -> %2F
:  -> %3A
?  -> %3F
&  -> %26
```

### 5. Create MySQL Database

Login to MySQL:

```powershell
mysql -u root -p
```

Run:

```sql
CREATE DATABASE jeevan_raksha_pharmacy;
EXIT;
```

### 6. Create Tables

If the `migrations` folder is already present, run only:

```powershell
flask db upgrade
```

If migrations are not present, run:

```powershell
flask db init
flask db migrate -m "initial schema"
flask db upgrade
```

### 7. Insert Sample Data

PowerShell:

```powershell
Get-Content database/seed.sql | mysql -u root -p jeevan_raksha_pharmacy
```

CMD:

```cmd
mysql -u root -p jeevan_raksha_pharmacy < database\seed.sql
```

### 8. Start Server

```powershell
python run.py
```

Server runs at:

```text
http://localhost:8080
```

Health check:

```text
GET http://localhost:8080/health
```

## Response Format

All APIs return a consistent response envelope.

Success:

```json
{
  "status": "success",
  "data": {}
}
```

Paginated success:

```json
{
  "status": "success",
  "totalElements": 5,
  "totalPages": 1,
  "page": 0,
  "size": 10,
  "data": []
}
```

Error:

```json
{
  "status": "error",
  "code": "VALIDATION_ERROR",
  "message": "Request body failed validation.",
  "timestamp": "2026-05-11T10:30:00",
  "errors": [
    {
      "field": "phone",
      "issue": "is required"
    }
  ]
}
```

## Pagination, Sorting, And Filtering

Standard list parameters:

```text
page=0
size=10
sort=name
order=asc
```

Examples:

```text
GET /api/customers?page=0&size=10&sort=name&order=asc
GET /api/customers?city=Mumbai&page=0&size=10
GET /api/medicines?category=Tablet&page=0&size=10
GET /api/medicines?supplierId=1&minPrice=30&maxPrice=150
GET /api/orders?from=2026-01-01&to=2026-12-31&page=0&size=10
```

## API Endpoint Summary

Base URL:

```text
http://localhost:8080
```

### Customers

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/customers` | List customers with pagination and city filter |
| GET | `/api/customers/{customerId}` | Customer profile with order summary |
| POST | `/api/customers` | Register customer |
| PUT | `/api/customers/{customerId}` | Update customer |
| DELETE | `/api/customers/{customerId}` | Delete customer if no orders exist |
| GET | `/api/customers/{customerId}/orders` | Customer order history |
| GET | `/api/customers/top-spenders` | Loyalty/top spender data |

Create customer JSON:

```json
{
  "name": "Kiran Desai",
  "phone": "9011223344",
  "city": "Pune"
}
```

### Suppliers

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/suppliers` | List suppliers with medicine counts |
| GET | `/api/suppliers/{supplierId}` | Supplier profile with medicines |
| POST | `/api/suppliers` | Register supplier |
| PUT | `/api/suppliers/{supplierId}` | Update supplier |
| DELETE | `/api/suppliers/{supplierId}` | Delete supplier if no medicines are linked |
| GET | `/api/suppliers/{supplierId}/medicines` | Supplier medicine list |

Create supplier JSON:

```json
{
  "supplierName": "Sun Pharma Distributors",
  "contactPerson": "Meena Joshi",
  "phone": "080-556677"
}
```

### Medicines

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/medicines` | List medicines with filters and pagination |
| GET | `/api/medicines/{medicineId}` | Medicine details |
| POST | `/api/medicines` | Add medicine |
| PUT | `/api/medicines/{medicineId}` | Update medicine |
| DELETE | `/api/medicines/{medicineId}` | Delete medicine if not in orders |
| GET | `/api/medicines/by-category/{category}` | Medicines by category |
| GET | `/api/medicines/by-supplier/{supplierId}` | Medicines by supplier |
| GET | `/api/medicines/price-range?min=30&max=150` | Medicines by price range |

Create medicine JSON:

```json
{
  "name": "Calpol 500",
  "category": "Tablet",
  "price": 35.0,
  "stockQuantity": 300,
  "expiryDate": "2027-06-30",
  "supplierId": 3
}
```

### Orders

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/orders` | Place order and deduct stock |
| GET | `/api/orders/{orderId}` | Order details |
| GET | `/api/orders` | Admin order list with filters |
| GET | `/api/orders/by-date-range` | Orders and revenue in date range |
| DELETE | `/api/orders/{orderId}` | Cancel order and restore stock |
| GET | `/api/orders/by-payment-mode/{mode}` | Orders by payment mode |
| GET | `/api/orders/{orderId}/invoice` | Invoice-ready JSON |

Create order JSON:

```json
{
  "customerId": 1,
  "paymentMode": "UPI",
  "items": [
    {
      "medicineId": 1,
      "quantity": 5
    },
    {
      "medicineId": 4,
      "quantity": 2
    }
  ]
}
```

Order business rules:

- Customer must exist.
- Medicine must exist.
- Quantity must be positive.
- Stock must be available.
- Stock deduction happens in the same database transaction.
- `priceAtOrder` stores the medicine price at sale time.
- Cancellation restores stock in the same database transaction.

### Inventory

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/inventory` | Full stock overview |
| GET | `/api/inventory/low-stock?threshold=50` | Low-stock alerts |
| PATCH | `/api/inventory/{medicineId}/restock` | Add stock and create audit log |

Restock JSON:

```json
{
  "additionalQuantity": 200,
  "reason": "New shipment received from Apollo Distributors"
}
```

### Reports & Analytics

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/reports/revenue?from=2026-01-01&to=2026-12-31` | Revenue summary |
| GET | `/api/reports/revenue-by-payment-mode` | Revenue grouped by payment mode |
| GET | `/api/reports/bestsellers?limit=5` | Bestselling medicines |
| GET | `/api/reports/customer-with-most-orders` | VIP customer by order count |
| GET | `/api/reports/expired-medicines` | Expiry audit |
| GET | `/api/reports/inventory-audit?threshold=50` | Low-stock supplier audit |

### Global Search

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/search?q=dolo&type=all` | Search medicines and suppliers |

Search type options:

```text
all
medicines
suppliers
```

Example:

```text
GET http://localhost:8080/api/search?q=dolo&type=all
```

## Frontend Integration Notes

- Frontend should call the API using the base URL `http://localhost:8080`.
- All successful responses include `status: "success"`.
- All failed responses include `status: "error"`, an error `code`, and `message`.
- For tables, use `page`, `size`, `sort`, and `order`.
- For form submissions, send `Content-Type: application/json`.
- POST, PUT, and PATCH routes expect JSON request bodies.
- DELETE routes do not require request bodies.
- Order placement may return `409 INSUFFICIENT_STOCK` conflict responses when stock is not enough.
- Customer phone must be unique.
- Supplier delete can fail if medicines are linked.
- Medicine delete can fail if the medicine is part of order history.

Example JavaScript fetch:

```javascript
const response = await fetch("http://localhost:8080/api/medicines?page=0&size=10");
const result = await response.json();

if (result.status === "success") {
  console.log(result.data);
} else {
  console.error(result.code, result.message);
}
```

Create order from React:

```javascript
await fetch("http://localhost:8080/api/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify({
    customerId: 1,
    paymentMode: "UPI",
    items: [
      { medicineId: 1, quantity: 2 }
    ]
  })
});
```

## Common Errors And Meaning

| Code | Meaning |
| --- | --- |
| `CUSTOMER_NOT_FOUND` | Customer ID does not exist |
| `SUPPLIER_NOT_FOUND` | Supplier ID does not exist |
| `MEDICINE_NOT_FOUND` | Medicine ID does not exist |
| `ORDER_NOT_FOUND` | Order ID does not exist |
| `INSUFFICIENT_STOCK` | Requested quantity is greater than stock |
| `CUSTOMER_HAS_ORDERS` | Cannot delete customer with linked orders |
| `SUPPLIER_HAS_MEDICINES` | Cannot delete supplier with linked medicines |
| `MEDICINE_IN_ORDER` | Cannot delete medicine used in orders |
| `DUPLICATE_PHONE` | Customer phone already exists |
| `VALIDATION_ERROR` | Request body or query parameter is invalid |
| `INTERNAL_SERVER_ERROR` | Unexpected backend/database error |

## Useful Test URLs

```text
http://localhost:8080/health
http://localhost:8080/api/customers
http://localhost:8080/api/suppliers
http://localhost:8080/api/medicines
http://localhost:8080/api/orders
http://localhost:8080/api/inventory
http://localhost:8080/api/reports/revenue
http://localhost:8080/api/search?q=dolo&type=all
```

## Verification Status

The full smoke test was run against MySQL:

```text
TOTAL: 38
PASSED: 38
FAILED: 0
```

The smoke test covered GET, POST, PUT, PATCH, and DELETE APIs using temporary
records and cleaned them after verification.

## Notes For Deployment Or Future Extension

This structure is suitable for course and team handoff work. For production,
the next recommended additions are:

- Authentication and authorization
- CORS configuration for frontend domains
- Request schema library such as Marshmallow or Pydantic
- Unit and integration tests in a `tests/` folder
- Dockerfile and docker-compose for MySQL plus Flask
- Production WSGI server such as Gunicorn or Waitress
