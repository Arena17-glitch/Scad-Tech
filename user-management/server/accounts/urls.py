from __future__ import annotations

from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .frappe_views import (
    FrappeCreateIssueView,
    FrappeCreateTodoView,
    FrappeEmailView,
    FrappeFileUploadView,
    FrappeIssuesView,
    FrappeTodosView,
    FrappeUserProfileView,
)
from .otp_views import (
    AssignStaffWithOTPView,
    ForgotPasswordResetView,
    RegisterWithOTPView,
    SendOTPView,
    VerifyOTPView,
)
from .views import (
    ChangePasswordView,
    DashboardStatsView,
    HealthCheckView,
    LoginView,
    LogoutView,
    MeView,
    RegisterView,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/otp/send/", SendOTPView.as_view(), name="auth-otp-send"),
    path("auth/otp/verify/", VerifyOTPView.as_view(), name="auth-otp-verify"),
    path("auth/register-otp/", RegisterWithOTPView.as_view(), name="auth-register-otp"),
    path("auth/forgot-password/reset/", ForgotPasswordResetView.as_view(), name="auth-forgot-password-reset"),
    path("users/assign-staff-otp/", AssignStaffWithOTPView.as_view(), name="users-assign-staff-otp"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("dashboard/stats/", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("frappe/issues/", FrappeIssuesView.as_view(), name="frappe-issues"),
    path("frappe/issues/create/", FrappeCreateIssueView.as_view(), name="frappe-issue-create"),
    path("frappe/todos/", FrappeTodosView.as_view(), name="frappe-todos"),
    path("frappe/todos/create/", FrappeCreateTodoView.as_view(), name="frappe-todo-create"),
    path("frappe/send-email/", FrappeEmailView.as_view(), name="frappe-send-email"),
    path("frappe/upload-file/", FrappeFileUploadView.as_view(), name="frappe-upload-file"),
    path("frappe/profile/", FrappeUserProfileView.as_view(), name="frappe-profile-sync"),
    path("", include(router.urls)),
]
