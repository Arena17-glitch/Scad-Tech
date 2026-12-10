import { Box, Chip, Stack, Typography } from "@mui/material";
import { Navigate, Route, Routes } from "react-router-dom";
import DashboardCard from "../components/DashboardCard";
import PermissionGuard from "../components/PermissionGuard";
import ProtectedRoute from "../components/ProtectedRoute";
import BlankLayout from "../layouts/blank/BlankLayout";
import FullLayout from "../layouts/full/FullLayout";
import LoginPage from "../views/auth/LoginPage";
import RegisterPage from "../views/auth/RegisterPage";
import DashboardPage from "../views/dashboard/DashboardPage";
import UnauthorizedPage from "../views/errors/UnauthorizedPage";
import ProfilePage from "../views/profile/ProfilePage";

/**
 * Placeholder slot for Person 3's feature views (/users, /roles, /audit-logs).
 * Replace with lazy-loaded views once implemented.
 */
function ModuleSlotPlaceholder({ title, permission }) {
  return (
    <DashboardCard title={title} subtitle="Module slot ready for integration">
      <Stack spacing={1.5} alignItems="flex-start">
        <Typography variant="body1" color="text.secondary">
          This route is protected and ready for the {title} module implementation.
        </Typography>
        <Box>
          <Chip
            label={`Required permission: ${permission}`}
            size="small"
            sx={{ bgcolor: "primary.light", color: "primary.main" }}
          />
        </Box>
      </Stack>
    </DashboardCard>
  );
}

export default function Router() {
  return (
    <Routes>
      {/* Public / Blank Layout Routes */}
      <Route element={<BlankLayout />}>
        <Route path="/auth/login" element={<LoginPage />} />
        <Route path="/auth/register" element={<RegisterPage />} />
        <Route path="/403" element={<UnauthorizedPage />} />
      </Route>

      {/* Protected / Modernize Full Layout Routes */}
      <Route element={<ProtectedRoute />}>
        <Route element={<FullLayout />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/profile" element={<ProfilePage />} />

          {/* Person 3 Route Slots (RBAC Permission-Gated) */}
          <Route element={<PermissionGuard requiredPermission="users.view" />}>
            <Route
              path="/users"
              element={
                <ModuleSlotPlaceholder
                  title="Users Management"
                  permission="users.view"
                />
              }
            />
          </Route>
          <Route element={<PermissionGuard requiredPermission="roles.view" />}>
            <Route
              path="/roles"
              element={
                <ModuleSlotPlaceholder
                  title="Roles & Permissions"
                  permission="roles.view"
                />
              }
            />
          </Route>
          <Route element={<PermissionGuard requiredPermission="audit.view" />}>
            <Route
              path="/audit-logs"
              element={
                <ModuleSlotPlaceholder
                  title="Audit Logs"
                  permission="audit.view"
                />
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
