# Role-Based User Management Module (React + Django)

A full-stack **User Management & Role-Based Access Control (RBAC)** web application built with **React**, **Material UI (Modernize React Free UI + ApexCharts)**, **Django**, and **Django REST Framework** with **SimpleJWT** authentication, granular permission enforcement, audit logging, and a ready-to-import **Postman Collection**.

---

## 1. Key Features

- **JWT Authentication & Session Security:**
  - Email + password login (`USERNAME_FIELD = "email"`), public registration (strictly assigns the standard `Buyer` role), access/refresh token rotation (`ROTATE_REFRESH_TOKENS=True`, `BLACKLIST_AFTER_ROTATION=True`), and server-side token blacklisting on logout.
  - Frontend Axios interceptor queues concurrent `401` requests during token refresh and cleanly logs out if refresh fails.
- **Role-Based Access Control (RBAC) — 7 Built-in User Types & Custom Roles:**
  - 7 built-in system roles (**Superadmin**, **Admin**, **Warehouse Manager**, **SKU Manager**, **Materials**, **Account**, **Buyer**) plus custom role creation mapped to **18 granular permissions** across 9 modules (`dashboard`, `users`, `roles`, `audit`, `inventory`, `sku`, `materials`, `finance`, `orders`).
  - Dual enforcement: backend DRF permission classes (`HasPermission`, `IsAdminRole`) return `403 Forbidden`, while the React frontend filters sidebar navigation, hides unauthorized actions, and redirects unauthorized routes to `/403`.
- **Hierarchy & Self-Lockout Guards:**
  - Public registration ignores any role overrides and enforces `Buyer`.
  - Self-profile updates (`PATCH /api/v1/auth/me/`) only permit `full_name`, `phone`, `department`, and `avatar_url`.
  - Only `Superadmin` holds `roles.manage` and can assign, edit, deactivate, or delete `Superadmin` accounts.
  - Prevents deleting, deactivating, or demoting the last active `Superadmin`, and blocks deleting system roles (`is_system=True`) or roles with assigned users.
- **Users Directory & CRUD (`/users`):**
  - Debounced search (`full_name`, `email`, `department`, `phone`), role & active-status filters, server-side pagination, status toggle switch, role reassignment, and create/edit/delete modals.
- **Roles & Permission Matrix (`/roles`):**
  - Role overview cards showing user counts and permission chips, plus a grouped module-by-module **Permission Matrix** modal.
- **Security & RBAC Audit Trail (`/audit-logs`):**
  - Immutable log of `LOGIN`, `REGISTER`, `USER_CREATED`, `USER_UPDATED`, `USER_STATUS_CHANGED`, `USER_ROLE_CHANGED`, `USER_DELETED`, `ROLE_CREATED`, `ROLE_UPDATED`, `ROLE_DELETED`, and `PASSWORD_CHANGED` events with actor, target, IP address, timestamp, and JSON details.
- **Modernize React Free UI:**
  - Styled after `https://modernize-react-free.netlify.app/dashboard` with `ModernizeLogo`, pastel auth backdrop, **Plus Jakarta Sans** typography, `#5D87FF` / `#49BEFF` palette, and **ApexCharts** (`bar`, `donut`, and `area` sparkline) dashboard widgets.

---

## 2. Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend (`client/`)** | React 18.3, Vite 6, React Router DOM v6, Material UI v6, Tabler Icons, ApexCharts (`apexcharts`, `react-apexcharts`), Axios |
| **Backend (`server/`)** | Python 3.11+ (verified on 3.14.4), Django, Django REST Framework, `djangorestframework-simplejwt` (`token_blacklist`), `django-cors-headers`, `django-filter` |
| **Database** | SQLite (`db.sqlite3`) by default; configurable for PostgreSQL via `server/.env` |
| **API Testing** | Postman Collection v2.1 + Local Environment (`postman/`) |

---

## 3. System Roles & Permission Summary

| Role | Slug | Perms | Key Capabilities |
| :--- | :--- | :---: | :--- |
| **Superadmin** | `superadmin` | 18 | Full governance (`roles.manage`, `audit.view`, `users.*`, all operational modules) |
| **Admin** | `admin` | 17 | User management, audit logs, role viewing, and all operational modules (cannot modify `Superadmin`) |
| **Warehouse Manager** | `warehouse-manager` | 7 | `dashboard.view`, `users.view` (read-only), `inventory.*`, `sku.view`, `materials.view`, `orders.view` |
| **SKU Manager** | `sku-manager` | 5 | `dashboard.view`, `sku.*`, `inventory.view`, `materials.view` |
| **Materials** | `materials` | 5 | `dashboard.view`, `materials.*`, `inventory.view`, `sku.view` |
| **Account** | `account` | 5 | `dashboard.view`, `users.view` (read-only), `finance.*`, `orders.view` |
| **Buyer** *(default signup)* | `buyer` | 4 | `dashboard.view`, `orders.view`, `orders.create`, `sku.view` |

---

## 4. Setup & Running Locally

### 1. Backend (`server/`)
```powershell
cd user-management\server
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_rbac
python manage.py runserver 8000
```

### 2. Frontend (`client/`)
```powershell
cd user-management\client
npm install
npm run dev
```
- Opens at **http://localhost:5173/** with `/api` proxied to `http://localhost:8000`.

### 3. Demo Credentials (`seed_rbac`)
| Role | Email | Password |
| :--- | :--- | :--- |
| **Superadmin** | `superadmin@example.com` | `SuperAdmin@12345` |
| **Admin** | `admin@example.com` | `Admin@12345` |
| **Warehouse Manager** | `warehouse@example.com` | `Warehouse@12345` |
| **SKU Manager** | `sku@example.com` | `Sku@12345` |
| **Materials** | `materials@example.com` | `Materials@12345` |
| **Account** | `account@example.com` | `Account@12345` |
| **Buyer** | `buyer@example.com` | `Buyer@12345` |

### 4. Postman Collection
Import `postman/User_Management_API.postman_collection.json` and `postman/User_Management_Local.postman_environment.json`, select **User Management Local (Django :8000)**, and run any **Login** request first to auto-store `access_token` and `refresh_token`.
