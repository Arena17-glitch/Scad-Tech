from __future__ import annotations

from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase, APIRequestFactory

from accounts.models import User
from rbac.models import AuditLog, Permission, Role
from rbac.permissions import HasPermission, IsAdminRole, IsSelfOrHasPermission


class RBACAndAuditAPITests(APITestCase):
    """Tests for permissions, roles CRUD, system role protection, and audit logs."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_rbac")
        cls.admin_user = User.objects.get(email="admin@example.com")
        cls.manager_user = User.objects.get(email="manager@example.com")
        cls.standard_user = User.objects.get(email="user@example.com")
        cls.admin_role = Role.objects.get(slug="admin")
        cls.user_role = Role.objects.get(slug="user")

    def _auth_as(self, email: str, password: str):
        resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['tokens']['access']}")

    def test_permissions_endpoint_returns_all_eight_system_permissions(self):
        self._auth_as("admin@example.com", "Admin@12345")
        resp = self.client.get("/api/v1/permissions/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 8)
        codes = {item["code"] for item in resp.data}
        self.assertEqual(
            codes,
            {
                "dashboard.view",
                "users.view",
                "users.create",
                "users.edit",
                "users.delete",
                "roles.view",
                "roles.manage",
                "audit.view",
            },
        )

    def test_custom_role_crud_and_guards(self):
        self._auth_as("admin@example.com", "Admin@12345")

        # Create custom role
        create_resp = self.client.post(
            "/api/v1/roles/",
            {
                "name": "Auditor",
                "description": "Can inspect dashboard and audit logs.",
                "permission_codes": ["dashboard.view", "audit.view"],
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        role_id = create_resp.data["id"]
        self.assertEqual(create_resp.data["slug"], "auditor")
        self.assertFalse(create_resp.data["is_system"])
        self.assertEqual(set(create_resp.data["permission_codes"]), {"dashboard.view", "audit.view"})

        # Update custom role permissions
        patch_resp = self.client.patch(
            f"/api/v1/roles/{role_id}/",
            {"permission_codes": ["dashboard.view", "users.view", "audit.view"]},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(patch_resp.data["permission_codes"]),
            {"dashboard.view", "users.view", "audit.view"},
        )

        # Assign user to custom role -> deletion must be blocked
        custom_role = Role.objects.get(pk=role_id)
        temp_user = User.objects.create_user(
            email="auditor@example.com",
            password="User@12345",
            full_name="Audit Specialist",
            role=custom_role,
        )
        blocked_del = self.client.delete(f"/api/v1/roles/{role_id}/")
        self.assertEqual(blocked_del.status_code, status.HTTP_400_BAD_REQUEST)

        # Reassign user away -> deletion succeeds
        temp_user.role = self.user_role
        temp_user.save(update_fields=["role"])
        ok_del = self.client.delete(f"/api/v1/roles/{role_id}/")
        self.assertEqual(ok_del.status_code, status.HTTP_204_NO_CONTENT)

    def test_system_roles_cannot_be_deleted_or_have_slug_renamed(self):
        self._auth_as("admin@example.com", "Admin@12345")

        del_resp = self.client.delete(f"/api/v1/roles/{self.user_role.id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_400_BAD_REQUEST)

        rename_slug_resp = self.client.patch(
            f"/api/v1/roles/{self.user_role.id}/",
            {"slug": "member"},
            format="json",
        )
        self.assertEqual(rename_slug_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_audit_logs_pagination_action_filter_and_search(self):
        self._auth_as("admin@example.com", "Admin@12345")
        resp = self.client.get("/api/v1/audit-logs/?action=LOGIN&search=admin@example.com")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["action"], AuditLog.ACTION_LOGIN)

    def test_custom_permission_classes_behavior(self):
        factory = APIRequestFactory()
        request = factory.get("/api/v1/users/")

        request.user = self.admin_user
        self.assertTrue(IsAdminRole().has_permission(request, None))
        self.assertTrue(HasPermission("users.delete").has_permission(request, None))

        request.user = self.standard_user
        self.assertFalse(IsAdminRole().has_permission(request, None))
        self.assertFalse(HasPermission("users.view").has_permission(request, None))

        perm = IsSelfOrHasPermission("users.view")
        self.assertTrue(perm.has_object_permission(request, None, self.standard_user))
        self.assertFalse(perm.has_object_permission(request, None, self.admin_user))

        request.user = self.manager_user
        self.assertTrue(perm.has_object_permission(request, None, self.admin_user))
