import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Divider,
  Grid2 as Grid,
  LinearProgress,
  Stack,
  Typography,
} from "@mui/material";
import {
  IconActivity,
  IconRefresh,
  IconShieldCheck,
  IconUserCheck,
  IconUsers,
  IconUsersGroup,
} from "@tabler/icons-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getApiErrorMessage } from "../../api/client";
import { getDashboardStatsApi } from "../../api/dashboard.api";
import DashboardCard from "../../components/DashboardCard";
import { useAuth } from "../../context/AuthContext";

function KpiCard({ title, value, subtitle, icon: Icon, color, bgColor }) {
  return (
    <Card elevation={0} sx={{ height: "100%" }}>
      <CardContent sx={{ p: 3 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="flex-start" spacing={2}>
          <Box>
            <Typography variant="subtitle2" color="text.secondary" mb={1}>
              {title}
            </Typography>
            <Typography variant="h3" fontWeight={700}>
              {value}
            </Typography>
            <Typography variant="body2" color="text.secondary" mt={1}>
              {subtitle}
            </Typography>
          </Box>
          <Box
            sx={{
              width: 44,
              height: 44,
              borderRadius: "7px",
              bgcolor: bgColor,
              color,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
            }}
          >
            <Icon size={22} stroke={1.8} />
          </Box>
        </Stack>
      </CardContent>
    </Card>
  );
}

const ROLE_WELCOME_COPY = {
  admin:
    "You have full administrative access to manage users, configure custom roles, and inspect security audit logs.",
  manager:
    "You have read access to the organization directory, roles overview, and team activity metrics.",
  user:
    "Welcome to your workspace. You can view system summary metrics and manage your personal profile and password.",
};

export default function DashboardPage() {
  const { user, hasPermission } = useAuth();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchStats = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getDashboardStatsApi();
      setStats(data);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not load dashboard metrics."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  const roleSlug = user?.role?.slug || "user";
  const roleName = user?.role?.name || "User";
  const totalUsers = stats?.total_users ?? 0;

  if (loading && !stats) {
    return (
      <Box sx={{ py: 8, display: "flex", justifyContent: "center" }}>
        <CircularProgress color="primary" />
      </Box>
    );
  }

  return (
    <Stack spacing={3}>
      {/* Welcome Banner */}
      <Card
        elevation={0}
        sx={{
          background: "linear-gradient(135deg, #ECF2FF 0%, #E8F7FF 100%)",
          borderColor: "#DCE6FF",
        }}
      >
        <CardContent sx={{ p: 3 }}>
          <Stack
            direction={{ xs: "column", sm: "row" }}
            justifyContent="space-between"
            alignItems={{ xs: "flex-start", sm: "center" }}
            spacing={2}
          >
            <Box>
              <Stack direction="row" spacing={1} alignItems="center" mb={0.75}>
                <Typography variant="h4" fontWeight={700}>
                  Welcome back, {user?.full_name || "User"}
                </Typography>
                <Chip
                  label={roleName}
                  size="small"
                  color="primary"
                  sx={{ height: 24, fontWeight: 700 }}
                />
              </Stack>
              <Typography variant="body1" color="text.secondary">
                {ROLE_WELCOME_COPY[roleSlug] || ROLE_WELCOME_COPY.user}
              </Typography>
            </Box>

            <Stack direction="row" spacing={1} flexShrink={0}>
              {hasPermission("users.view") ? (
                <Button component={Link} to="/users" variant="contained" color="primary">
                  Manage Users
                </Button>
              ) : null}
              <Button component={Link} to="/profile" variant="outlined" color="primary">
                My Profile
              </Button>
            </Stack>
          </Stack>
        </CardContent>
      </Card>

      {error ? (
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" startIcon={<IconRefresh size={16} />} onClick={fetchStats}>
              Retry
            </Button>
          }
        >
          {error}
        </Alert>
      ) : null}

      {/* KPI Summary Cards */}
      <Grid container spacing={3}>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
          <KpiCard
            title="Total Users"
            value={totalUsers}
            subtitle="Registered accounts"
            icon={IconUsers}
            color="#5D87FF"
            bgColor="#ECF2FF"
          />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
          <KpiCard
            title="Active Users"
            value={stats?.active_users ?? 0}
            subtitle={`${stats?.inactive_users ?? 0} inactive accounts`}
            icon={IconUserCheck}
            color="#13DEB9"
            bgColor="#E6FFFA"
          />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
          <KpiCard
            title="Roles Count"
            value={stats?.total_roles ?? 0}
            subtitle="Configured RBAC roles"
            icon={IconUsersGroup}
            color="#49BEFF"
            bgColor="#E8F7FF"
          />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
          <KpiCard
            title="My Role"
            value={roleName}
            subtitle={user?.department || "No department set"}
            icon={IconShieldCheck}
            color="#FFAE1F"
            bgColor="#FEF5E5"
          />
        </Grid>
      </Grid>

      {/* Role Distribution & Recent Activity */}
      <Grid container spacing={3}>
        <Grid size={{ xs: 12, md: 5 }}>
          <DashboardCard
            title="Role Distribution"
            subtitle="User breakdown across system roles"
            sx={{ height: "100%" }}
          >
            {stats?.users_by_role?.length ? (
              <Stack spacing={2.25}>
                {stats.users_by_role.map((roleItem) => {
                  const percent = totalUsers > 0 ? Math.round((roleItem.count / totalUsers) * 100) : 0;
                  return (
                    <Box key={roleItem.id || roleItem.slug}>
                      <Stack direction="row" justifyContent="space-between" alignItems="center" mb={0.75}>
                        <Stack direction="row" spacing={1} alignItems="center">
                          <Typography variant="subtitle2" fontWeight={600}>
                            {roleItem.name}
                          </Typography>
                          <Chip
                            label={roleItem.slug}
                            size="small"
                            sx={{
                              height: 20,
                              fontSize: "11px",
                              bgcolor: "grey.100",
                              color: "text.secondary",
                            }}
                          />
                        </Stack>
                        <Typography variant="subtitle2" fontWeight={700}>
                          {roleItem.count} ({percent}%)
                        </Typography>
                      </Stack>
                      <LinearProgress
                        variant="determinate"
                        value={percent}
                        sx={{
                          height: 8,
                          borderRadius: 4,
                          bgcolor: "primary.light",
                        }}
                      />
                    </Box>
                  );
                })}
              </Stack>
            ) : (
              <Typography variant="body1" color="text.secondary">
                No role distribution data available yet.
              </Typography>
            )}
          </DashboardCard>
        </Grid>

        <Grid size={{ xs: 12, md: 7 }}>
          <DashboardCard
            title="Recent Activity"
            subtitle={
              hasPermission("audit.view")
                ? "Latest security and user management events"
                : "Your recent account activity"
            }
            action={
              <Button
                size="small"
                startIcon={<IconRefresh size={16} />}
                onClick={fetchStats}
                disabled={loading}
              >
                Refresh
              </Button>
            }
            sx={{ height: "100%" }}
          >
            {stats?.recent_activity?.length ? (
              <Stack divider={<Divider flexItem />} spacing={1.5}>
                {stats.recent_activity.map((event) => (
                  <Stack
                    key={event.id}
                    direction={{ xs: "column", sm: "row" }}
                    justifyContent="space-between"
                    alignItems={{ xs: "flex-start", sm: "center" }}
                    spacing={1}
                    py={0.5}
                  >
                    <Stack direction="row" spacing={1.5} alignItems="center">
                      <Box
                        sx={{
                          width: 34,
                          height: 34,
                          borderRadius: "7px",
                          bgcolor: "primary.light",
                          color: "primary.main",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          flexShrink: 0,
                        }}
                      >
                        <IconActivity size={17} />
                      </Box>
                      <Box>
                        <Typography variant="subtitle2" fontWeight={600}>
                          {event.actor?.full_name || event.actor?.email || "System"}{" "}
                          <Typography component="span" variant="body1" color="text.secondary">
                            — {event.target_label || event.target_type}
                          </Typography>
                        </Typography>
                        <Typography variant="body2" color="text.secondary">
                          {new Date(event.created_at).toLocaleString()}
                        </Typography>
                      </Box>
                    </Stack>

                    <Chip
                      label={event.action}
                      size="small"
                      sx={{
                        bgcolor: "secondary.light",
                        color: "secondary.dark",
                        fontSize: "11px",
                      }}
                    />
                  </Stack>
                ))}
              </Stack>
            ) : (
              <Typography variant="body1" color="text.secondary">
                No recent activity recorded yet.
              </Typography>
            )}
          </DashboardCard>
        </Grid>
      </Grid>
    </Stack>
  );
}
