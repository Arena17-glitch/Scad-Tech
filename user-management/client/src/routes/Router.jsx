import { lazy, Suspense } from "react";
import { Box, CircularProgress } from "@mui/material";
import { Navigate, Route, Routes } from "react-router-dom";
import PermissionGuard from "../components/PermissionGuard";
import ProtectedRoute from "../components/ProtectedRoute";
import BlankLayout from "../layouts/blank/BlankLayout";
import FullLayout from "../layouts/full/FullLayout";
import ForgotPasswordPage from "../views/auth/ForgotPasswordPage";
import LoginPage from "../views/auth/LoginPage";
import RegisterPage from "../views/auth/RegisterPage";
import DashboardPage from "../views/dashboard/DashboardPage";
import UnauthorizedPage from "../views/errors/UnauthorizedPage";
import ProfilePage from "../views/profile/ProfilePage";

const UsersPage = lazy(() => import("../views/users/UsersPage"));
const RolesPage = lazy(() => import("../views/roles/RolesPage"));
const AuditLogsPage = lazy(() => import("../views/audit/AuditLogsPage"));

function LazyPage({ children }) {
  return (
    <Suspense
      fallback={
        <Box
          sx={{
            minHeight: "40vh",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <CircularProgress color="primary" />
        </Box>
      }
    >
      {children}
    </Suspense>
  );
}

export default function Router() {
  return (
    <Routes>
      {/* Public / Blank Layout Routes */}
      <Route element={<BlankLayout />}>
        <Route path="/auth/login" element={<LoginPage />} />
        <Route path="/auth/register" element={<RegisterPage />} />
        <Route path="/auth/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/403" element={<UnauthorizedPage />} />
      </Route>

      {/* Protected / Modernize Full Layout Routes */}
      <Route element={<ProtectedRoute />}>
        <Route element={<FullLayout />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/profile" element={<ProfilePage />} />

          {/* Person 3 RBAC Feature Routes */}
          <Route element={<PermissionGuard requiredPermission="users.view" />}>
            <Route
              path="/users"
              element={
                <LazyPage>
                  <UsersPage />
                </LazyPage>
              }
            />
          </Route>
          <Route element={<PermissionGuard requiredPermission="roles.view" />}>
            <Route
              path="/roles"
              element={
                <LazyPage>
                  <RolesPage />
                </LazyPage>
              }
            />
          </Route>
          <Route element={<PermissionGuard requiredPermission="audit.view" />}>
            <Route
              path="/audit-logs"
              element={
                <LazyPage>
                  <AuditLogsPage />
                </LazyPage>
              }
            />
          </Route>
        </Route>
      </Route>

      {/* Fallback */}
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
