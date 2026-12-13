# System Architecture

Inventory Management System, maintained version (branch `maintenance/all-mrs`).

## 1. Overview

A client–server web application. A React single-page application calls a Django REST Framework API, which stores data in SQLite through the Django ORM. Users are authenticated with Django sessions and CSRF protection.

## 2. Component diagram

```mermaid
flowchart TD
  U[User's browser]
  subgraph Frontend["Frontend: React + Vite"]
    PG[Pages and components]
    RT[Routes and ProtectedRoute]
    API[API services and Axios client]
  end
  subgraph Backend["Backend: Django + DRF"]
    URL[inventory/urls.py]
    PERM[permissions.py]
    VIEWS[views/ package]
    REP[views_reports.py]
    SER[serializers.py]
    MOD[models.py]
  end
  DB[(SQLite)]
  MEDIA[(media/ images)]

  U --> RT --> PG --> API
  API -->|HTTP + session cookie + CSRF| URL
  URL --> PERM
  PERM --> VIEWS
  PERM --> REP
  VIEWS --> SER --> MOD
  REP --> MOD
  MOD --> DB
  MOD --> MEDIA
```

## 3. Backend modules

| Module | Responsibility |
|---|---|
| `views/auth.py` | Login, logout, CSRF cookie, current user |
| `views/users.py` | Users, password requests, account status |
| `views/roles.py` | Roles and permissions |
| `views/catalog.py` | Categories, units, parties, products |
| `views/sales.py` | Sales |
| `views/purchases.py` | Purchases |
| `views/returns.py` | Sale returns (credit notes) and purchase returns (debit notes) |
| `views/stock.py` | Damaged stock, stock adjustments, activity log |
| `views/dashboard.py` | Dashboard, transactions, payments |
| `views/pagination.py` | Optional pagination (`?page=`) |
| `views_reports.py` | Report endpoints |

## 4. Data model

```mermaid
erDiagram
  USER ||--|| USERPROFILE : has
  USER ||--o{ PERMISSION : has
  USER ||--o{ PASSWORDCHANGEREQUEST : makes
  USER ||--o{ SALE : records
  USER |o--o{ ACTIVITY : performs
  ROLE ||--o{ ROLEPERMISSION : defines
  CATEGORY |o--o{ PRODUCT : groups
  UNIT |o--o{ PRODUCT : measures
  PARTY |o--o{ PRODUCT : supplies
  PARTY |o--o{ SALE : buys
  PARTY ||--o{ PURCHASE : sells
  PARTY ||--o{ PAYMENT : has
  SALE ||--o{ SALEITEM : contains
  PRODUCT |o--o{ SALEITEM : listed_in
  PURCHASE ||--o{ PURCHASEITEM : contains
  PRODUCT ||--o{ PURCHASEITEM : listed_in
  SALE ||--o{ SALERETURN : has
  SALERETURN ||--o{ SALERETURNITEM : contains
  PURCHASE ||--o{ PURCHASERETURN : has
  PURCHASERETURN ||--o{ PURCHASERETURNITEM : contains
  PRODUCT ||--o{ DAMAGEDSTOCK : has
  PRODUCT ||--o{ STOCKADJUSTMENT : has
```

## 5. Request flow: creating a sale

```mermaid
sequenceDiagram
  participant U as User
  participant R as React (SaleForm)
  participant A as API (views/sales.py)
  participant M as Models
  participant D as Database
  U->>R: Add items and confirm
  R->>A: POST /api/sales/create/
  A->>A: Check session and sales:create
  A->>M: Serializer creates Sale and SaleItems
  M->>D: Lock product, check stock, deduct
  alt Enough stock
    M->>D: Save sale and payment record
    A-->>R: Success
  else Not enough stock
    M-->>A: Validation error
    A-->>R: Error, changes rolled back
  end
```

## 6. Security and data integrity

- Session authentication with CSRF; the API requires login by default.
- Permissions are set per user, per module (view, create, update, delete). The Owner role has full access.
- Users can change only their own account unless they have administrative permission.
- Sales, returns, damaged stock and adjustments run in database transactions and reject changes that would make stock negative.
- Environment settings (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, CORS and CSRF origins) are read from `.env`.

## 7. Changes from the original system

| Area | Original | Maintained |
|---|---|---|
| Views | One large `views.py` | `views/` package split by domain |
| Returns | Not supported | Credit and debit notes |
| Tests | Empty stub | 94 backend tests |
| Excel export | `xlsx` and ExcelJS | ExcelJS only |

## 8. Known limitations

- SQLite does not provide true row-level locking; concurrency should be validated on PostgreSQL or MySQL.
- There are no automated frontend tests.
- A customer waiting list (backorder) is not implemented.

