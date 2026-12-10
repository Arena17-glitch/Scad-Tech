# Role-Based User Management API (Django REST Framework)

Backend REST API for Role-Based Access Control (RBAC) user management built with Django, Django REST Framework, SimpleJWT (with token blacklisting & rotation), `django-cors-headers`, and `django-filter`.

---

## Tech Stack

- **Python**: 3.11+ recommended (tested locally on Python 3.9.6 with Django 4.2 LTS; `requirements.txt` supports Django 4.2–5.x)
- **Framework**: Django + Django REST Framework
- **Authentication**: `djangorestframework-simplejwt` (`ROTATE_REFRESH_TOKENS=True`, `BLACKLIST_AFTER_ROTATION=True`)
- **Filtering / Search / Ordering**: `django-filter` + DRF `SearchFilter` & `OrderingFilter`
- **Database**: SQLite (`db.sqlite3`) by default, configurable for PostgreSQL via `.env`
- **CORS**: Configured for `http://localhost:5173`

---

## Quick Start

### 1. Create & activate virtual environment

**macOS / Linux:**
```bash
cd server
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
cd server
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

To switch from SQLite to PostgreSQL, update `.env`:
```env
DB_ENGINE=django.db.backends.postgresql
DB_NAME=user_management
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432
```

### 3. Run migrations & seed RBAC data

```bash
python manage.py migrate
python manage.py seed_rbac
```

`seed_rbac` is idempotent and seeds:
- **8 permissions**: `dashboard.view`, `users.view`, `users.create`, `users.edit`, `users.delete`, `roles.view`, `roles.manage`, `audit.view`
- **3 system roles**: `Admin`, `Manager`, `User`
- **Demo accounts**:
  - `admin@example.com` / `Admin@12345` (Admin)
  - `manager@example.com` / `Manager@12345` (Manager)
  - `user@example.com` / `User@12345` (User)
- **7 sample team members** across departments for pagination and filtering

### 4. Start the development server on port `8000`

```bash
python manage.py runserver 8000
```

### 5. Run the test suite

```bash
python manage.py test
```

---

## API Endpoints (`/api/v1/`)

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health/` | Public | Health check & database connectivity |
| `POST` | `/api/v1/auth/register/` | Public | Register new user (always assigned `User` role) |
| `POST` | `/api/v1/auth/login/` | Public | Email/password login returning user, role, permissions & JWTs |
| `POST` | `/api/v1/auth/refresh/` | Public | Rotate refresh token and blacklist previous refresh token |
| `POST` | `/api/v1/auth/logout/` | Authenticated | Blacklist submitted `refresh` token |
| `GET`, `PATCH` | `/api/v1/auth/me/` | Authenticated | View or update own profile (`full_name`, `phone`, `department`, `avatar_url`) |
| `POST` | `/api/v1/auth/change-password/` | Authenticated | Validate `current_password`, `new_password`, `confirm_password` |
| `GET` | `/api/v1/dashboard/stats/` | `dashboard.view` | Aggregate metrics + activity (sensitive system logs omitted for non-`audit.view` roles) |
| `GET`, `POST` | `/api/v1/users/` | `users.view` / `users.create` | Paginated user list (`?search=`, `?role=`, `?is_active=`, `?ordering=`, `?page=`, `?page_size=`) & create |
| `GET`, `PATCH`, `DELETE` | `/api/v1/users/{id}/` | `users.view` / `users.edit` / `users.delete` | User detail, update, and delete |
| `PATCH` | `/api/v1/users/{id}/status/` | `users.edit` | Activate/deactivate user (`{ "is_active": bool }`) |
| `PATCH` | `/api/v1/users/{id}/role/` | `users.edit` | Reassign user role (`{ "role_id": int }`) |
| `GET` | `/api/v1/permissions/` | `roles.view` | List all 8 system permissions |
| `GET`, `POST` | `/api/v1/roles/` | `roles.view` / `roles.manage` | List roles (with `permission_codes` & `user_count`) and create custom roles |
| `GET`, `PATCH`, `DELETE` | `/api/v1/roles/{id}/` | `roles.view` / `roles.manage` | View, update, or delete custom roles |
| `GET` | `/api/v1/audit-logs/` | `audit.view` | Paginated audit trail (`?action=`, `?search=`) |
