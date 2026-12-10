# Role-Based User Management Module (React + Django) — 3-Person Team Plan & Antigravity Prompts

## UI Reference
- **Live Reference:** https://modernize-react-free.netlify.app/dashboard
- **Design System (Modernize React Free / MUI):**
  - **Typography:** `Plus Jakarta Sans`, sans-serif
  - **Palette:** Primary `#5D87FF` (light `#ECF2FF`, dark `#4570EA`), Secondary `#49BEFF` (light `#E8F7FF`), Success `#13DEB9`, Warning `#FFAE1F`, Error `#FA896B`, Text Primary `#2A3547`, Text Secondary `#5A6A85`, Border `#E5EAEF`, Page Background `#FFFFFF` / subtle `#F8FAFC`
  - **Layout:** Left vertical Sidebar (`270px` width, rounded active pill `#5D87FF` with white text), Top AppBar Header (`70px`, search/role chip + profile avatar dropdown), Dashboard cards (`border-radius: 7px`, soft elevation `0 9px 17.5px rgb(0 0 0 / 5%)`), `BlankLayout` centered card for `/auth/login` and `/auth/register`.

---

## Shared API & RBAC Contract (Frozen Across All 3 Teammates)

- **Backend Base URL:** `http://localhost:8000`
- **Frontend Base URL:** `http://localhost:5173` (Vite proxies `/api` -> `http://localhost:8000`)
- **API Prefix:** `/api/v1`
- **Postman Collection:** `user-management/postman/User_Management_API.postman_collection.json`
- **Postman Environment:** `user-management/postman/User_Management_Local.postman_environment.json`

### System Permission Codes
| Code | Description | Admin | Manager | User |
| :--- | :--- | :---: | :---: | :---: |
| `dashboard.view` | View dashboard overview | Yes | Yes | Yes (own summary) |
| `users.view` | View user directory & user details | Yes | Yes | No |
| `users.create` | Create new users | Yes | No | No |
| `users.edit` | Edit user details, status, and role | Yes | No | No |
| `users.delete` | Delete users | Yes | No | No |
| `roles.view` | View roles and permission matrix | Yes | Yes | No |
| `roles.manage` | Create, edit, and delete custom roles | Yes | No | No |
| `audit.view` | View security & RBAC audit logs | Yes | No | No |

### Seeded Demo Accounts (Created by `python manage.py seed_rbac`)
| Role | Email | Password |
| :--- | :--- | :--- |
| `Admin` | `admin@example.com` | `Admin@12345` |
| `Manager` | `manager@example.com` | `Manager@12345` |
| `User` | `user@example.com` | `User@12345` |

---

## Prompt 1 — Person 1: Django Backend (Auth, JWT, RBAC & REST APIs)

> Copy everything inside the code block below and paste it into **Person 1's Antigravity chat**.

```text
You are Person 1 (Backend Engineer) building the Django REST API for our Role-Based User Management Module inside:
`c:\Users\Admin\OneDrive\Desktop\Scad\user-management\server`

Read the Postman collection first so every endpoint path, HTTP method, query param, request body, and response field matches 100%:
`c:\Users\Admin\OneDrive\Desktop\Scad\user-management\postman\User_Management_API.postman_collection.json`

### Tech Stack & Setup
- Python 3.11+ with virtual environment (`venv`), Django 5.x, Django REST Framework, `djangorestframework-simplejwt` (with `rest_framework_simplejwt.token_blacklist`), `django-cors-headers`, and `django-filter`.
- SQLite for local dev (`db.sqlite3`), structured cleanly so PostgreSQL can be swapped via environment variables (`.env` + `.env.example`).
- Enable CORS for `http://localhost:5173`.
- Use `AUTH_USER_MODEL = "accounts.User"` (email-based login: `USERNAME_FIELD = "email"`).

### Data Models (`accounts` / `rbac` apps)
1. **Permission**: `code` (unique slug, e.g. `users.view`), `name`, `module` (`dashboard`, `users`, `roles`, `audit`), `description`.
2. **Role**: `name` (unique), `slug` (unique), `description`, `permissions` (ManyToMany to `Permission`), `is_system` (bool, true for `Admin`, `Manager`, `User`), `created_at`, `updated_at`.
3. **User** (inherits `AbstractBaseUser` + `PermissionsMixin`):
   - `email` (unique), `full_name`, `phone` (blank), `department` (blank), `avatar_url` (blank)
   - `role` (ForeignKey to `Role`, PROTECT, nullable only before seeding)
   - `is_active` (bool, default True), `is_staff` (bool, default False), `is_superuser` (bool, default False)
   - `last_login`, `created_at`, `updated_at`
4. **AuditLog**: `actor` (FK User, SET_NULL null=True), `action` (`LOGIN`, `REGISTER`, `USER_CREATED`, `USER_UPDATED`, `USER_STATUS_CHANGED`, `USER_ROLE_CHANGED`, `USER_DELETED`, `ROLE_CREATED`, `ROLE_UPDATED`, `ROLE_DELETED`, `PASSWORD_CHANGED`), `target_type`, `target_id`, `target_label`, `details` (JSONField), `ip_address`, `created_at`.

### RBAC Permissions & Security Rules
- Implement custom DRF permission classes: `HasPermission("code")` (reads `request.user.role.permissions`), `IsAdminRole`, and `IsSelfOrHasPermission("users.view")`.
- Standard `User` role MUST receive `403 Forbidden` on `/api/v1/users/`, `/api/v1/roles/`, and `/api/v1/audit-logs/`.
- `Manager` role has `dashboard.view`, `users.view`, `roles.view` (read-only on users & roles; `403 Forbidden` on POST/PATCH/DELETE users or roles and on `/api/v1/audit-logs/`).
- `Admin` role has all 8 permissions: `dashboard.view`, `users.view`, `users.create`, `users.edit`, `users.delete`, `roles.view`, `roles.manage`, `audit.view`.
- Safety guards:
  - Public `/api/v1/auth/register/` MUST always assign the `User` role (ignore any `role` field in payload).
  - `/api/v1/auth/me/` PATCH MUST only allow updating `full_name`, `phone`, `department`, `avatar_url` (never `role` or `is_active`).
  - Admin cannot deactivate, delete, or demote themselves if they are the last active Admin.
  - System roles (`is_system=True`) cannot be deleted or have their slug renamed; roles with assigned users cannot be deleted.
  - `POST /api/v1/auth/logout/` blacklists the submitted `refresh` token.
  - Rotate refresh tokens and blacklist after rotation (`ROTATE_REFRESH_TOKENS=True`, `BLACKLIST_AFTER_ROTATION=True`).

### Required Endpoints (under `/api/v1/`)
1. `GET /api/v1/health/` -> `{ "status": "ok", "database": "connected" }`
2. `POST /api/v1/auth/register/` -> `{ "user": {...}, "tokens": { "access", "refresh" } }` (201)
3. `POST /api/v1/auth/login/` -> `{ "user": {...}, "tokens": { "access", "refresh" } }` (200) — include `role: { id, name, slug }` and `permissions: ["..."]` inside `user`
4. `POST /api/v1/auth/refresh/` -> `{ "access", "refresh" }`
5. `POST /api/v1/auth/logout/` -> blacklists refresh token (200/204)
6. `GET, PATCH /api/v1/auth/me/` -> current user with `role` and `permissions`
7. `POST /api/v1/auth/change-password/` -> validates `current_password`, `new_password`, `confirm_password`
8. `GET /api/v1/dashboard/stats/` -> returns `total_users`, `active_users`, `inactive_users`, `total_roles`, `users_by_role`, and `recent_activity` (for `User` role, omit sensitive system logs and return personal summary)
9. `GET, POST /api/v1/users/` -> paginated (`count`, `next`, `previous`, `results`), supports `?search=`, `?role=` (slug or id), `?is_active=`, `?ordering=`, `?page=`, `?page_size=`
10. `GET, PATCH, DELETE /api/v1/users/{id}/`
11. `PATCH /api/v1/users/{id}/status/` -> `{ "is_active": bool }`
12. `PATCH /api/v1/users/{id}/role/` -> `{ "role_id": int }`
13. `GET /api/v1/permissions/` -> all 8 system permissions
14. `GET, POST /api/v1/roles/` -> list & create custom roles with `permission_codes: [...]` and `user_count`
15. `GET, PATCH, DELETE /api/v1/roles/{id}/`
16. `GET /api/v1/audit-logs/` -> paginated, filterable by `?action=` and `?search=` (`audit.view` only)

### Seed Command & Tests
- Create `python manage.py seed_rbac` (idempotent) to seed the 8 permissions, 3 system roles (`Admin`, `Manager`, `User`), and demo users:
  - `admin@example.com` / `Admin@12345` (Admin)
  - `manager@example.com` / `Manager@12345` (Manager)
  - `user@example.com` / `User@12345` (User)
  - Plus 5-8 sample team members across departments so pagination/filtering work out of the box.
- Write comprehensive `APITestCase` tests covering registration role enforcement, login/refresh/logout blacklist, profile updates, Admin vs Manager vs User 200/403 RBAC checks, and self-lockout prevention.
- Run migrations, `seed_rbac`, and `python manage.py test`, and verify all tests pass. Leave a clear `server/README.md` with setup and run instructions on port `8000`.
```

---

## Prompt 2 — Person 2: React Frontend (Modernize UI Shell, Theme, Auth & Protected Routes)

> Copy everything inside the code block below and paste it into **Person 2's Antigravity chat**.

```text
You are Person 2 (Frontend Core & Auth Engineer) building the React + Material UI foundation, Modernize UI shell, Authentication flow, Dashboard, and Profile module inside:
`c:\Users\Admin\OneDrive\Desktop\Scad\user-management\client`

### UI Reference & Design Fidelity
Replicate the clean visual design of **Modernize React Free** (`https://modernize-react-free.netlify.app/dashboard`):
- Framework: Vite + React 18/19, React Router DOM v6/v7, Material UI (`@mui/material`, `@mui/icons-material`, `@emotion/react`, `@emotion/styled`), `@tabler/icons-react`, and `axios`.
- Load **Plus Jakarta Sans** Google Font in `index.html` and configure MUI theme (`src/theme/theme.js`, `src/theme/DefaultColors.js`, `src/theme/Typography.js`):
  - Primary: `#5D87FF` (`light: #ECF2FF`, `dark: #4570EA`)
  - Secondary: `#49BEFF` (`light: #E8F7FF`, `dark: #23AFDB`)
  - Success: `#13DEB9` (`light: #E6FFFA`), Warning: `#FFAE1F` (`light: #FEF5E5`), Error: `#FA896B` (`light: #FDEDE8`)
  - Text primary: `#2A3547`, Text secondary: `#5A6A85`, Border/Divider: `#E5EAEF`
  - Card styling: `borderRadius: 7px`, clean subtle border/shadow (`0 9px 17.5px rgba(0,0,0,0.05)`), generous whitespace.
- Proxy `/api` to `http://localhost:8000` in `vite.config.js` (and support `VITE_API_URL=/api/v1` in `.env.example`).

### Folder Ownership (Do NOT step on Person 3's folders)
You own:
- `client/package.json`, `vite.config.js`, `index.html`, `.env.example`
- `src/theme/*`
- `src/api/client.js`, `src/api/auth.api.js`, `src/api/dashboard.api.js`
- `src/context/AuthContext.jsx`
- `src/components/ProtectedRoute.jsx`, `src/components/PermissionGuard.jsx`, `src/components/DashboardCard.jsx`
- `src/layouts/full/` (`FullLayout.jsx`, `sidebar/Sidebar.jsx`, `sidebar/SidebarItems.js`, `header/Header.jsx`, `header/ProfileMenu.jsx`)
- `src/layouts/blank/BlankLayout.jsx`
- `src/views/auth/LoginPage.jsx`, `src/views/auth/RegisterPage.jsx`
- `src/views/dashboard/DashboardPage.jsx`
- `src/views/profile/ProfilePage.jsx`
- `src/views/errors/UnauthorizedPage.jsx` (`/403`)
- `src/routes/Router.jsx`, `src/App.jsx`, `src/main.jsx`

Leave clean placeholder views or lazy route slots in `src/routes/Router.jsx` and menu items in `src/layouts/full/sidebar/SidebarItems.js` for Person 3's views (`/users`, `/roles`, `/audit-logs`) gated by `permission` keys (`users.view`, `roles.view`, `audit.view`).

### Backend API Contract (Django on `/api/v1`)
- `POST /api/v1/auth/login/` -> `{ email, password }` -> `{ user: { id, email, full_name, phone, department, avatar_url, is_active, role: { id, name, slug }, permissions: [...] }, tokens: { access, refresh } }`
- `POST /api/v1/auth/register/` -> `{ full_name, email, password, confirm_password, department }` -> `{ user, tokens }`
- `POST /api/v1/auth/refresh/` -> `{ refresh }` -> `{ access, refresh }`
- `POST /api/v1/auth/logout/` -> `{ refresh }`
- `GET, PATCH /api/v1/auth/me/` -> current user + role + permissions
- `POST /api/v1/auth/change-password/` -> `{ current_password, new_password, confirm_password }`
- `GET /api/v1/dashboard/stats/` -> `{ total_users, active_users, inactive_users, total_roles, users_by_role, recent_activity }`

### Core Requirements
1. **Axios Client (`src/api/client.js`)**: Attach `Authorization: Bearer <access>` automatically; on `401`, refresh once using queued promise handling so concurrent requests wait cleanly; if refresh fails, clear session and redirect to `/auth/login`.
2. **Auth & RBAC Context (`src/context/AuthContext.jsx`)**: Persist tokens safely, hydrate `/auth/me/` on app boot, expose `user`, `isAuthenticated`, `loading`, `login`, `register`, `logout`, `refreshProfile`, `hasPermission(code)`, `hasAnyPermission([...])`, and `hasRole(slug)`.
3. **Route & UI Guards**:
   - `ProtectedRoute`: redirects unauthenticated users to `/auth/login` (preserving return location).
   - `PermissionGuard`: checks `hasPermission(requiredPermission)`; renders `/403` (`UnauthorizedPage`) if denied.
   - **Sidebar RBAC Filtering**: Only show nav items the user has permission for (`Dashboard` for all authenticated users, `Users` if `users.view`, `Roles & Permissions` if `roles.view`, `Audit Logs` if `audit.view`, `My Profile` for all).
4. **Pages**:
   - **LoginPage (`/auth/login`)**: Centered Modernize card with brand logo, email/password form, error banner, link to Register, plus convenient "Quick Demo Fill" chips for `Admin`, `Manager`, and `User` demo accounts (`admin@example.com` / `Admin@12345`, `manager@example.com` / `Manager@12345`, `user@example.com` / `User@12345`).
   - **RegisterPage (`/auth/register`)**: Centered Modernize card with validation (`full_name`, `email`, `department`, `password`, `confirm_password`).
   - **DashboardPage (`/dashboard`)**: Modernize KPI summary cards (Total Users, Active Users, Roles Count, My Role badge), Role Distribution breakdown card, and Recent Activity / Welcome card tailored to the user's role.
   - **ProfilePage (`/profile`)**: Edit own profile (`full_name`, `phone`, `department`) + Change Password form + read-only display of assigned Role and effective permission badges.
5. Verify the Vite build (`npm run build`) succeeds with zero errors and document frontend setup in `client/README.md`.
```

---

## Prompt 3 — Person 3: React RBAC Modules (Users, Roles/Permissions, Audit Logs & QA)

> Copy everything inside the code block below and paste it into **Person 3's Antigravity chat** (after Person 2 has initialized `user-management/client/`, or coordinate the shared files listed below).

```text
You are Person 3 (Frontend RBAC Feature & QA Engineer) building the Role-Based User Management, Roles & Permissions Matrix, and Audit Log modules in:
`c:\Users\Admin\OneDrive\Desktop\Scad\user-management\client`
and verifying full-stack integration against the Django API in `user-management/server` and the Postman collection at:
`c:\Users\Admin\OneDrive\Desktop\Scad\user-management\postman\User_Management_API.postman_collection.json`

### UI Reference & Design Consistency
Match the **Modernize React Free** (`https://modernize-react-free.netlify.app/dashboard`) MUI theme already configured in `src/theme/` (Plus Jakarta Sans, `#5D87FF` primary, `#49BEFF` secondary, `#13DEB9` success, `#FA896B` error, `#FFAE1F` warning, `DashboardCard`, clean tables with subtle hover and rounded `Chip` role/status badges).

### Folder Ownership
You own:
- `src/api/users.api.js`
- `src/api/roles.api.js`
- `src/api/audit.api.js`
- `src/views/users/UsersPage.jsx`, `src/views/users/UserFormDialog.jsx`, `src/views/users/DeleteUserDialog.jsx`
- `src/views/roles/RolesPage.jsx`, `src/views/roles/RoleFormDialog.jsx`
- `src/views/audit/AuditLogsPage.jsx`
- Wire your 3 routes (`/users`, `/roles`, `/audit-logs`) into `src/routes/Router.jsx` wrapped with `<PermissionGuard>` and ensure `src/layouts/full/sidebar/SidebarItems.js` links to them.

### Features to Build
1. **Users Management (`/users`, requires `users.view`)**:
   - Top toolbar inside a Modernize `DashboardCard`: search input (debounced name/email search), Role filter dropdown, Status filter (`All`, `Active`, `Inactive`), and **"Add User"** button (visible ONLY if `hasPermission("users.create")`).
   - MUI Table columns: Avatar + Full Name + Email, Department, Role (`Chip` color-coded by role), Status (`Switch` toggle if `hasPermission("users.edit")`, otherwise read-only status `Chip`; disable toggle on current user's own row), Created Date, Actions (`Edit`, `Delete` gated strictly by `users.edit` and `users.delete`).
   - Server-side pagination (`TablePagination` bound to DRF `count`, `page`, `page_size`).
   - **UserFormDialog**: Create mode (requires `full_name`, `email`, `password`, `role_id`, `department`, `phone`, `is_active`) and Edit mode (updates profile fields + `role_id` via `PATCH /api/v1/users/{id}/` & `/role/`). Display DRF field errors cleanly under inputs.
   - **DeleteUserDialog**: Confirmation modal preventing self-deletion.
   - For a `Manager` user (`users.view` only), display a clear subtle info banner ("Read-only directory access") and hide all create/edit/delete controls.

2. **Roles & Permissions Matrix (`/roles`, requires `roles.view`)**:
   - Display all roles as clean Modernize cards or structured table showing Role Name, `System` vs `Custom` badge, description, assigned user count, and permission count.
   - **"Create Custom Role"** button (visible ONLY if `hasPermission("roles.manage")`).
   - **RoleFormDialog**: Name, slug (auto-generated from name for new roles), description, and a **grouped Permission Matrix** (checkboxes grouped by module: `Dashboard`, `Users`, `Roles`, `Audit`) populated dynamically from `GET /api/v1/permissions/`.
   - Edit Role & Delete Custom Role actions (disable delete on `is_system === true` roles or roles with `user_count > 0` with tooltip explanation).

3. **Audit Logs (`/audit-logs`, requires `audit.view` — Admin only)**:
   - Filterable by `action` type (`LOGIN`, `REGISTER`, `USER_CREATED`, `USER_UPDATED`, `USER_STATUS_CHANGED`, `USER_ROLE_CHANGED`, `USER_DELETED`, `ROLE_CREATED`, `ROLE_UPDATED`, `ROLE_DELETED`, `PASSWORD_CHANGED`) and search query.
   - Paginated MUI Table showing Timestamp, Actor (`email` / name), Action `Chip`, Target (`target_type` + `target_label`), IP Address, and expandable/tooltip JSON details.

4. **Integration & QA Verification**:
   - Run `npm run build` in `client/` and fix any lint/import/build errors.
   - Start Django (`python manage.py runserver`) and Vite (`npm run dev`) if available, and verify all 3 roles (`Admin`, `Manager`, `User`) end-to-end:
     - `Admin`: Full CRUD on Users, Roles, Audit Logs, Profile.
     - `Manager`: Can view Dashboard, Users (read-only), Roles (read-only); receives `403` / Unauthorized on `/audit-logs` and cannot see edit/delete buttons.
     - `User`: Sees Dashboard & My Profile only; redirected to `/403` if navigating manually to `/users`, `/roles`, or `/audit-logs`.
   - Cross-check all endpoints against `user-management/postman/User_Management_API.postman_collection.json` and update any discrepancies only if documented.
```
