from __future__ import annotations

SYSTEM_PERMISSIONS = [
    {
        "code": "dashboard.view",
        "name": "View Dashboard",
        "module": "dashboard",
        "description": "Access the dashboard overview and statistics.",
    },
    {
        "code": "users.view",
        "name": "View Users",
        "module": "users",
        "description": "View user list and user profile details.",
    },
    {
        "code": "users.create",
        "name": "Create Users",
        "module": "users",
        "description": "Create new user accounts.",
    },
    {
        "code": "users.edit",
        "name": "Edit Users",
        "module": "users",
        "description": "Update user details, status, and role assignments.",
    },
    {
        "code": "users.delete",
        "name": "Delete Users",
        "module": "users",
        "description": "Delete user accounts.",
    },
    {
        "code": "roles.view",
        "name": "View Roles",
        "module": "roles",
        "description": "View roles and available system permissions.",
    },
    {
        "code": "roles.manage",
        "name": "Manage Roles",
        "module": "roles",
        "description": "Create, update, and delete custom roles.",
    },
    {
        "code": "audit.view",
        "name": "View Audit Logs",
        "module": "audit",
        "description": "View security and user-management audit logs.",
    },
]

SYSTEM_ROLES = [
    {
        "name": "Admin",
        "slug": "admin",
        "description": "Full administrative access across users, roles, and audit logs.",
        "is_system": True,
        "permission_codes": [p["code"] for p in SYSTEM_PERMISSIONS],
    },
    {
        "name": "Manager",
        "slug": "manager",
        "description": "Read-only access to dashboard, users, and roles.",
        "is_system": True,
        "permission_codes": ["dashboard.view", "users.view", "roles.view"],
    },
    {
        "name": "User",
        "slug": "user",
        "description": "Standard user access to personal dashboard and profile.",
        "is_system": True,
        "permission_codes": ["dashboard.view"],
    },
]
