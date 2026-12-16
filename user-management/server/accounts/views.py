from __future__ import annotations

from django.db import connections
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from rbac.audit import log_audit_event
from rbac.models import AuditLog, Role
from rbac.permissions import HasPermission
from rbac.serializers import AuditLogSerializer

from .filters import UserFilter
from .models import User
from .serializers import (
    AdminUserCreateSerializer,
    AdminUserUpdateSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeUpdateSerializer,
    RegisterSerializer,
    UserDetailSerializer,
    UserRoleUpdateSerializer,
    UserStatusUpdateSerializer,
    is_last_active_admin,
)


def _issue_tokens_for_user(user: User) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


class HealthCheckView(APIView):
    """Health check verifying API availability and database connectivity."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return Response({"status": "ok", "database": "connected"}, status=status.HTTP_200_OK)
        except Exception:
            return Response(
                {"status": "error", "database": "disconnected"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class RegisterView(APIView):
    """Public registration endpoint that always assigns the standard User role."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        user = User.objects.select_related("role").prefetch_related("role__permissions").get(pk=user.pk)
        tokens = _issue_tokens_for_user(user)
        log_audit_event(
            actor=user,
            action=AuditLog.ACTION_REGISTER,
            target_type="user",
            target_id=user.id,
            target_label=user.email,
            details={"role": user.role.slug if user.role else None},
            request=request,
        )
        return Response(
            {
                "user": UserDetailSerializer(user).data,
                "tokens": tokens,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Authenticate user with email & password and issue JWT tokens."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get_authenticate_header(self, request) -> str:
        return "Bearer"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        tokens = _issue_tokens_for_user(user)
        log_audit_event(
            actor=user,
            action=AuditLog.ACTION_LOGIN,
            target_type="user",
            target_id=user.id,
            target_label=user.email,
            details={"role": user.role.slug if user.role else None},
            request=request,
        )
        return Response(
            {
                "user": UserDetailSerializer(user).data,
                "tokens": tokens,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Blacklist submitted refresh token on logout."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refresh_token = serializer.validated_data["refresh"]
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)


class MeView(APIView):
    """Retrieve or update the currently authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = (
            User.objects.select_related("role")
            .prefetch_related("role__permissions")
            .get(pk=request.user.pk)
        )
        return Response(UserDetailSerializer(user).data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = MeUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        user = (
            User.objects.select_related("role")
            .prefetch_related("role__permissions")
            .get(pk=request.user.pk)
        )
        return Response(UserDetailSerializer(user).data, status=status.HTTP_200_OK)


class ChangePasswordView(APIView):
    """Change password for the currently authenticated user."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password", "updated_at"])
        log_audit_event(
            actor=request.user,
            action=AuditLog.ACTION_PASSWORD_CHANGED,
            target_type="user",
            target_id=request.user.id,
            target_label=request.user.email,
            details={},
            request=request,
        )
        return Response({"detail": "Password changed successfully."}, status=status.HTTP_200_OK)


class DashboardStatsView(APIView):
    """Return role-appropriate dashboard metrics and activity summary."""

    permission_classes = [HasPermission("dashboard.view")]

    def get(self, request):
        user = request.user
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        inactive_users = total_users - active_users
        total_roles = Role.objects.count()

        users_by_role = list(
            Role.objects.annotate(count=Count("users", distinct=True))
            .order_by("id")
            .values("id", "name", "slug", "count")
        )

        has_audit_view = user.has_rbac_permission("audit.view")
        if has_audit_view:
            recent_logs = AuditLog.objects.select_related("actor").order_by("-created_at", "-id")[:10]
        else:
            # Omit sensitive system logs for users without audit.view; show only personal events.
            recent_logs = (
                AuditLog.objects.select_related("actor")
                .filter(actor=user)
                .order_by("-created_at", "-id")[:10]
            )

        personal_summary = {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "department": user.department,
            "role": (
                {"id": user.role.id, "name": user.role.name, "slug": user.role.slug}
                if user.role
                else None
            ),
            "is_active": user.is_active,
            "last_login": user.last_login,
            "created_at": user.created_at,
            "permissions": user.get_permission_codes(),
        }

        return Response(
            {
                "total_users": total_users,
                "active_users": active_users,
                "inactive_users": inactive_users,
                "total_roles": total_roles,
                "users_by_role": users_by_role,
                "recent_activity": AuditLogSerializer(recent_logs, many=True).data,
                "personal_summary": personal_summary,
            },
            status=status.HTTP_200_OK,
        )


class UserViewSet(viewsets.ModelViewSet):
    """CRUD and status/role endpoints for user management."""

    filterset_class = UserFilter
    search_fields = ["full_name", "email", "department", "phone"]
    ordering_fields = ["created_at", "updated_at", "full_name", "email", "last_login", "id"]
    ordering = ["-created_at", "-id"]

    def get_queryset(self):
        return (
            User.objects.select_related("role")
            .prefetch_related("role__permissions")
            .all()
        )

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [HasPermission("users.view")]
        if self.action == "create":
            return [HasPermission("users.create")]
        if self.action == "destroy":
            return [HasPermission("users.delete")]
        return [HasPermission("users.edit")]

    def get_serializer_class(self):
        if self.action == "create":
            return AdminUserCreateSerializer
        if self.action in {"update", "partial_update"}:
            return AdminUserUpdateSerializer
        if self.action == "status":
            return UserStatusUpdateSerializer
        if self.action == "role":
            return UserRoleUpdateSerializer
        return UserDetailSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        user = self.get_queryset().get(pk=user.pk)
        log_audit_event(
            actor=request.user,
            action=AuditLog.ACTION_USER_CREATED,
            target_type="user",
            target_id=user.id,
            target_label=user.email,
            details={"role": user.role.slug if user.role else None, "is_active": user.is_active},
            request=request,
        )
        return Response(UserDetailSerializer(user).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        old_is_active = instance.is_active
        old_role_slug = instance.role.slug if instance.role else None

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        user = self.get_queryset().get(pk=user.pk)

        new_role_slug = user.role.slug if user.role else None
        log_audit_event(
            actor=request.user,
            action=AuditLog.ACTION_USER_UPDATED,
            target_type="user",
            target_id=user.id,
            target_label=user.email,
            details={"updated_fields": list(request.data.keys())},
            request=request,
        )
        if old_is_active != user.is_active:
            log_audit_event(
                actor=request.user,
                action=AuditLog.ACTION_USER_STATUS_CHANGED,
                target_type="user",
                target_id=user.id,
                target_label=user.email,
                details={"previous_is_active": old_is_active, "new_is_active": user.is_active},
                request=request,
            )
        if old_role_slug != new_role_slug:
            log_audit_event(
                actor=request.user,
                action=AuditLog.ACTION_USER_ROLE_CHANGED,
                target_type="user",
                target_id=user.id,
                target_label=user.email,
                details={"previous_role": old_role_slug, "new_role": new_role_slug},
                request=request,
            )

        return Response(UserDetailSerializer(user).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        actor_is_super = bool(request.user.role and request.user.role.slug == "superadmin")
        if instance.role and instance.role.slug == "superadmin" and not actor_is_super:
            return Response(
                {"detail": "Only a Superadmin can delete a Superadmin account."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if is_last_active_admin(instance):
            return Response(
                {"detail": "Cannot delete the last active privileged administrator."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        target_id = instance.id
        target_email = instance.email
        target_role = instance.role.slug if instance.role else None
        instance.delete()
        log_audit_event(
            actor=request.user,
            action=AuditLog.ACTION_USER_DELETED,
            target_type="user",
            target_id=target_id,
            target_label=target_email,
            details={"role": target_role},
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["patch"], url_path="status")
    def status(self, request, pk=None):
        target_user = self.get_object()
        old_is_active = target_user.is_active
        serializer = UserStatusUpdateSerializer(
            data=request.data,
            context={"target_user": target_user, "request": request},
        )
        serializer.is_valid(raise_exception=True)
        new_is_active = serializer.validated_data["is_active"]
        target_user.is_active = new_is_active
        target_user.save(update_fields=["is_active", "updated_at"])
        target_user = self.get_queryset().get(pk=target_user.pk)

        log_audit_event(
            actor=request.user,
            action=AuditLog.ACTION_USER_STATUS_CHANGED,
            target_type="user",
            target_id=target_user.id,
            target_label=target_user.email,
            details={"previous_is_active": old_is_active, "new_is_active": new_is_active},
            request=request,
        )
        return Response(UserDetailSerializer(target_user).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["patch"], url_path="role")
    def role(self, request, pk=None):
        target_user = self.get_object()
        old_role_slug = target_user.role.slug if target_user.role else None
        serializer = UserRoleUpdateSerializer(
            data=request.data,
            context={"target_user": target_user, "request": request},
        )
        serializer.is_valid(raise_exception=True)
        new_role = serializer.validated_data["role_id"]
        target_user.role = new_role
        target_user.save(update_fields=["role", "updated_at"])
        target_user = self.get_queryset().get(pk=target_user.pk)

        log_audit_event(
            actor=request.user,
            action=AuditLog.ACTION_USER_ROLE_CHANGED,
            target_type="user",
            target_id=target_user.id,
            target_label=target_user.email,
            details={"previous_role": old_role_slug, "new_role": new_role.slug},
            request=request,
        )
        return Response(UserDetailSerializer(target_user).data, status=status.HTTP_200_OK)
