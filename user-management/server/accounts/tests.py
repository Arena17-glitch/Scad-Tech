from __future__ import annotations

from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from rbac.models import AuditLog, Role


class AuthAndUserManagementAPITests(APITestCase):
    """Comprehensive tests for auth, RBAC user management, and self-lockout protection."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_rbac")
        cls.admin_user = User.objects.get(email="admin@example.com")
        cls.manager_user = User.objects.get(email="manager@example.com")
        cls.standard_user = User.objects.get(email="user@example.com")

        cls.admin_role = Role.objects.get(slug="admin")
        cls.manager_role = Role.objects.get(slug="manager")
        cls.user_role = Role.objects.get(slug="user")

    def _login(self, email: str, password: str) -> dict:
        response = self.client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data

    def _auth_as(self, email: str, password: str) -> dict:
        data = self._login(email, password)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {data['tokens']['access']}")
        return data

    def test_health_check(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"status": "ok", "database": "connected"})

    def test_register_always_assigns_standard_user_role_and_ignores_privilege_fields(self):
        payload = {
            "email": "new.member@example.com",
            "full_name": "New Member",
            "password": "StrongPass@123",
            "confirm_password": "StrongPass@123",
            "department": "Engineering",
            "role": "admin",
            "role_id": self.admin_role.id,
            "is_staff": True,
            "is_superuser": True,
        }
        response = self.client.post("/api/v1/auth/register/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("user", response.data)
        self.assertIn("tokens", response.data)
        self.assertIn("access", response.data["tokens"])
        self.assertIn("refresh", response.data["tokens"])
        self.assertEqual(response.data["user"]["role"]["slug"], "user")
        self.assertEqual(response.data["user"]["permissions"], ["dashboard.view"])

        created = User.objects.get(email="new.member@example.com")
        self.assertEqual(created.role.slug, "user")
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertTrue(
            AuditLog.objects.filter(action=AuditLog.ACTION_REGISTER, actor=created).exists()
        )

    def test_login_includes_role_permissions_and_rejects_inactive_user(self):
        data = self._login("admin@example.com", "Admin@12345")
        self.assertEqual(data["user"]["role"]["slug"], "admin")
        self.assertEqual(len(data["user"]["permissions"]), 8)

        inactive = User.objects.get(email="sofia.martinez@example.com")
        self.assertFalse(inactive.is_active)
        resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": inactive.email, "password": "User@12345"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_rotates_and_blacklists_old_token_and_logout_blacklists(self):
        login_data = self._login("user@example.com", "User@12345")
        old_refresh = login_data["tokens"]["refresh"]

        refresh_resp = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": old_refresh},
            format="json",
        )
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_resp.data)
        self.assertIn("refresh", refresh_resp.data)
        new_refresh = refresh_resp.data["refresh"]
        self.assertNotEqual(old_refresh, new_refresh)

        # Reusing rotated-out refresh token must fail
        reuse_resp = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": old_refresh},
            format="json",
        )
        self.assertEqual(reuse_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Logout with current refresh token blacklists it
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh_resp.data['access']}")
        logout_resp = self.client.post(
            "/api/v1/auth/logout/",
            {"refresh": new_refresh},
            format="json",
        )
        self.assertIn(logout_resp.status_code, (status.HTTP_200_OK, status.HTTP_204_NO_CONTENT))

        # Using blacklisted refresh token after logout must fail
        after_logout_resp = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": new_refresh},
            format="json",
        )
        self.assertEqual(after_logout_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_get_and_restricted_patch(self):
        self._auth_as("user@example.com", "User@12345")

        get_resp = self.client.get("/api/v1/auth/me/")
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(get_resp.data["email"], "user@example.com")
        self.assertEqual(get_resp.data["role"]["slug"], "user")

        patch_resp = self.client.patch(
            "/api/v1/auth/me/",
            {
                "full_name": "Rohan Updated",
                "phone": "+1-555-9999",
                "department": "Platform",
                "avatar_url": "https://example.com/avatar.png",
                "role": self.admin_role.id,
                "role_id": self.admin_role.id,
                "is_active": False,
            },
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["full_name"], "Rohan Updated")
        self.assertEqual(patch_resp.data["phone"], "+1-555-9999")
        self.assertEqual(patch_resp.data["department"], "Platform")
        self.assertEqual(patch_resp.data["avatar_url"], "https://example.com/avatar.png")

        self.standard_user.refresh_from_db()
        self.assertEqual(self.standard_user.role.slug, "user")
        self.assertTrue(self.standard_user.is_active)

    def test_change_password(self):
        self._auth_as("user@example.com", "User@12345")

        wrong_resp = self.client.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": "WrongPassword!",
                "new_password": "NewStrong@123",
                "confirm_password": "NewStrong@123",
            },
            format="json",
        )
        self.assertEqual(wrong_resp.status_code, status.HTTP_400_BAD_REQUEST)

        mismatch_resp = self.client.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": "User@12345",
                "new_password": "NewStrong@123",
                "confirm_password": "Different@123",
            },
            format="json",
        )
        self.assertEqual(mismatch_resp.status_code, status.HTTP_400_BAD_REQUEST)

        ok_resp = self.client.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": "User@12345",
                "new_password": "NewStrong@123",
                "confirm_password": "NewStrong@123",
            },
            format="json",
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(
            AuditLog.objects.filter(
                action=AuditLog.ACTION_PASSWORD_CHANGED, actor=self.standard_user
            ).exists()
        )
        self.client.credentials()
        self._login("user@example.com", "NewStrong@123")

    def test_dashboard_stats_by_role_omits_sensitive_logs_for_non_audit_roles(self):
        # Generate an admin audit log that standard user must not see
        AuditLog.objects.create(
            actor=self.admin_user,
            action=AuditLog.ACTION_USER_DELETED,
            target_type="user",
            target_id="999",
            target_label="secret.deleted@example.com",
        )

        self._auth_as("user@example.com", "User@12345")
        user_resp = self.client.get("/api/v1/dashboard/stats/")
        self.assertEqual(user_resp.status_code, status.HTTP_200_OK)
        for key in (
            "total_users",
            "active_users",
            "inactive_users",
            "total_roles",
            "users_by_role",
            "recent_activity",
            "personal_summary",
        ):
            self.assertIn(key, user_resp.data)
        self.assertEqual(user_resp.data["personal_summary"]["email"], "user@example.com")
        # Ensure admin's sensitive log is omitted from standard user's recent_activity
        actions = [item["target_label"] for item in user_resp.data["recent_activity"]]
        self.assertNotIn("secret.deleted@example.com", actions)

        self._auth_as("admin@example.com", "Admin@12345")
        admin_resp = self.client.get("/api/v1/dashboard/stats/")
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        admin_labels = [item["target_label"] for item in admin_resp.data["recent_activity"]]
        self.assertIn("secret.deleted@example.com", admin_labels)

    def test_rbac_user_role_forbidden_on_protected_endpoints(self):
        self._auth_as("user@example.com", "User@12345")

        self.assertEqual(self.client.get("/api/v1/users/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f"/api/v1/users/{self.admin_user.id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.get("/api/v1/roles/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get("/api/v1/permissions/").status_code, status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            self.client.get("/api/v1/audit-logs/").status_code, status.HTTP_403_FORBIDDEN
        )

    def test_rbac_manager_is_read_only_on_users_and_roles_and_forbidden_on_audit(self):
        self._auth_as("manager@example.com", "Manager@12345")

        # Allowed reads
        self.assertEqual(self.client.get("/api/v1/users/").status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.get(f"/api/v1/users/{self.standard_user.id}/").status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.get("/api/v1/roles/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/v1/permissions/").status_code, status.HTTP_200_OK)

        # Forbidden writes & audit
        self.assertEqual(
            self.client.post(
                "/api/v1/users/",
                {
                    "email": "blocked@example.com",
                    "full_name": "Blocked",
                    "password": "User@12345",
                    "role_id": self.user_role.id,
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/v1/users/{self.standard_user.id}/",
                {"full_name": "Blocked Edit"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/v1/users/{self.standard_user.id}/status/",
                {"is_active": False},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/v1/users/{self.standard_user.id}/role/",
                {"role_id": self.manager_role.id},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"/api/v1/users/{self.standard_user.id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/roles/",
                {"name": "Auditor", "permission_codes": ["audit.view"]},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/v1/audit-logs/").status_code, status.HTTP_403_FORBIDDEN
        )

    def test_admin_users_crud_filtering_pagination_and_audit(self):
        self._auth_as("admin@example.com", "Admin@12345")

        # Pagination + filtering by role slug, role id, is_active, search, ordering
        list_resp = self.client.get("/api/v1/users/?page=1&page_size=3&ordering=full_name")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 10)
        self.assertEqual(len(list_resp.data["results"]), 3)

        by_slug = self.client.get("/api/v1/users/?role=manager")
        self.assertEqual(by_slug.status_code, status.HTTP_200_OK)
        self.assertEqual(by_slug.data["count"], 2)

        by_id = self.client.get(f"/api/v1/users/?role={self.manager_role.id}")
        self.assertEqual(by_id.status_code, status.HTTP_200_OK)
        self.assertEqual(by_id.data["count"], 2)

        inactive_only = self.client.get("/api/v1/users/?is_active=false")
        self.assertEqual(inactive_only.status_code, status.HTTP_200_OK)
        self.assertEqual(inactive_only.data["count"], 1)

        search_resp = self.client.get("/api/v1/users/?search=chirag")
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(search_resp.data["count"], 1)

        # Create user
        create_resp = self.client.post(
            "/api/v1/users/",
            {
                "email": "created.user@example.com",
                "full_name": "Created User",
                "password": "User@12345",
                "department": "QA",
                "role_id": self.user_role.id,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        created_id = create_resp.data["id"]

        # Status change
        status_resp = self.client.patch(
            f"/api/v1/users/{created_id}/status/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(status_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(status_resp.data["is_active"])

        # Role change
        role_resp = self.client.patch(
            f"/api/v1/users/{created_id}/role/",
            {"role_id": self.manager_role.id},
            format="json",
        )
        self.assertEqual(role_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(role_resp.data["role"]["slug"], "manager")

        # Delete user
        del_resp = self.client.delete(f"/api/v1/users/{created_id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(pk=created_id).exists())

    def test_last_active_admin_self_lockout_prevention(self):
        self._auth_as("admin@example.com", "Admin@12345")

        # Only 1 active Admin exists right now -> cannot deactivate, demote, or delete
        status_resp = self.client.patch(
            f"/api/v1/users/{self.admin_user.id}/status/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(status_resp.status_code, status.HTTP_400_BAD_REQUEST)

        role_resp = self.client.patch(
            f"/api/v1/users/{self.admin_user.id}/role/",
            {"role_id": self.user_role.id},
            format="json",
        )
        self.assertEqual(role_resp.status_code, status.HTTP_400_BAD_REQUEST)

        patch_resp = self.client.patch(
            f"/api/v1/users/{self.admin_user.id}/",
            {"is_active": False, "role_id": self.user_role.id},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_400_BAD_REQUEST)

        delete_resp = self.client.delete(f"/api/v1/users/{self.admin_user.id}/")
        self.assertEqual(delete_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Once a second active Admin exists, demoting the first one succeeds
        User.objects.create_user(
            email="second.admin@example.com",
            password="Admin@12345",
            full_name="Second Admin",
            role=self.admin_role,
            is_active=True,
        )
        allowed_demote = self.client.patch(
            f"/api/v1/users/{self.admin_user.id}/role/",
            {"role_id": self.manager_role.id},
            format="json",
        )
        self.assertEqual(allowed_demote.status_code, status.HTTP_200_OK)
        self.assertEqual(allowed_demote.data["role"]["slug"], "manager")
