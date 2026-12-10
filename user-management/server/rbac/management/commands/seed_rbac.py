from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from rbac.constants import SYSTEM_PERMISSIONS, SYSTEM_ROLES
from rbac.models import AuditLog, Permission, Role

User = get_user_model()

DEMO_USERS = [
    {
        "email": "admin@example.com",
        "password": "Admin@12345",
        "full_name": "Aarav Sharma",
        "phone": "+1-555-0101",
        "department": "Platform Administration",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=AS",
        "role_slug": "admin",
        "is_active": True,
        "is_staff": True,
        "is_superuser": True,
    },
    {
        "email": "manager@example.com",
        "password": "Manager@12345",
        "full_name": "Priya Nair",
        "phone": "+1-555-0102",
        "department": "Engineering",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=PN",
        "role_slug": "manager",
        "is_active": True,
        "is_staff": False,
        "is_superuser": False,
    },
    {
        "email": "user@example.com",
        "password": "User@12345",
        "full_name": "Rohan Verma",
        "phone": "+1-555-0103",
        "department": "Operations",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=RV",
        "role_slug": "user",
        "is_active": True,
        "is_staff": False,
        "is_superuser": False,
    },
]

SAMPLE_TEAM_MEMBERS = [
    {
        "email": "madhav.parmar@example.com",
        "password": "User@12345",
        "full_name": "Madhav Parmar",
        "phone": "+1-555-0104",
        "department": "Engineering",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=MP",
        "role_slug": "manager",
        "is_active": True,
    },
    {
        "email": "arham.fofriya@example.com",
        "password": "User@12345",
        "full_name": "Arham Fofriya",
        "phone": "+1-555-0105",
        "department": "Product",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=AF",
        "role_slug": "user",
        "is_active": True,
    },
    {
        "email": "chirag.patel@example.com",
        "password": "User@12345",
        "full_name": "Chirag Patel",
        "phone": "+1-555-0106",
        "department": "Security",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=CP",
        "role_slug": "user",
        "is_active": True,
    },
    {
        "email": "elena.rostova@example.com",
        "password": "User@12345",
        "full_name": "Elena Rostova",
        "phone": "+1-555-0107",
        "department": "Design",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=ER",
        "role_slug": "user",
        "is_active": True,
    },
    {
        "email": "david.kim@example.com",
        "password": "User@12345",
        "full_name": "David Kim",
        "phone": "+1-555-0108",
        "department": "Finance",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=DK",
        "role_slug": "user",
        "is_active": True,
    },
    {
        "email": "sofia.martinez@example.com",
        "password": "User@12345",
        "full_name": "Sofia Martinez",
        "phone": "+1-555-0109",
        "department": "Customer Support",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=SM",
        "role_slug": "user",
        "is_active": False,
    },
    {
        "email": "lucas.bennett@example.com",
        "password": "User@12345",
        "full_name": "Lucas Bennett",
        "phone": "+1-555-0110",
        "department": "Engineering",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=LB",
        "role_slug": "user",
        "is_active": True,
    },
]


class Command(BaseCommand):
    help = "Idempotently seed RBAC permissions, system roles, demo accounts, and sample users."

    @transaction.atomic
    def handle(self, *args, **options):
        permission_map: dict[str, Permission] = {}
        for perm_data in SYSTEM_PERMISSIONS:
            perm, _ = Permission.objects.update_or_create(
                code=perm_data["code"],
                defaults={
                    "name": perm_data["name"],
                    "module": perm_data["module"],
                    "description": perm_data["description"],
                },
            )
            permission_map[perm.code] = perm

        role_map: dict[str, Role] = {}
        for role_data in SYSTEM_ROLES:
            role, _ = Role.objects.update_or_create(
                slug=role_data["slug"],
                defaults={
                    "name": role_data["name"],
                    "description": role_data["description"],
                    "is_system": role_data["is_system"],
                },
            )
            role.permissions.set([permission_map[c] for c in role_data["permission_codes"]])
            role_map[role.slug] = role

        created_users = 0
        for entry in DEMO_USERS + SAMPLE_TEAM_MEMBERS:
            role = role_map[entry["role_slug"]]
            user, created = User.objects.get_or_create(
                email=entry["email"].lower(),
                defaults={
                    "full_name": entry["full_name"],
                    "phone": entry.get("phone", ""),
                    "department": entry.get("department", ""),
                    "avatar_url": entry.get("avatar_url", ""),
                    "role": role,
                    "is_active": entry.get("is_active", True),
                    "is_staff": entry.get("is_staff", False),
                    "is_superuser": entry.get("is_superuser", False),
                },
            )
            if created:
                user.set_password(entry["password"])
                user.save()
                created_users += 1
            else:
                # Keep demo role and flags aligned on re-seed without wiping user edits on team members.
                if entry in DEMO_USERS:
                    user.role = role
                    user.is_active = entry.get("is_active", True)
                    user.is_staff = entry.get("is_staff", False)
                    user.is_superuser = entry.get("is_superuser", False)
                    user.set_password(entry["password"])
                    user.save()

        admin_user = User.objects.filter(email="admin@example.com").first()
        if not AuditLog.objects.exists() and admin_user is not None:
            AuditLog.objects.create(
                actor=admin_user,
                action=AuditLog.ACTION_USER_CREATED,
                target_type="system",
                target_id=str(admin_user.id),
                target_label="RBAC Seed Initialization",
                details={"permissions": len(permission_map), "roles": len(role_map)},
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(permission_map)} permissions, {len(role_map)} system roles, "
                f"and {created_users} new user(s) (total users: {User.objects.count()})."
            )
        )
