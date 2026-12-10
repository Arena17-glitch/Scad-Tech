import { Visibility, VisibilityOff } from "@mui/icons-material";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Divider,
  IconButton,
  InputAdornment,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { IconShieldCheck } from "@tabler/icons-react";
import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { getApiErrorMessage } from "../../api/client";
import { useAuth } from "../../context/AuthContext";

const DEMO_ACCOUNTS = [
  { label: "Admin", email: "admin@example.com", password: "Admin@12345" },
  { label: "Manager", email: "manager@example.com", password: "Manager@12345" },
  { label: "User", email: "user@example.com", password: "User@12345" },
];

export default function LoginPage() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from?.pathname || "/dashboard";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (isAuthenticated) {
    return <Navigate to={redirectTo} replace />;
  }

  const handleDemoFill = (account) => {
    setEmail(account.email);
    setPassword(account.password);
    setError("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setError("Please enter both email and password.");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      await login(email.trim(), password);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, "Invalid email or password."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Box
      sx={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        p: 2,
      }}
    >
      <Card sx={{ width: "100%", maxWidth: 450, p: { xs: 1, sm: 2 } }} elevation={0}>
        <CardContent>
          {/* Brand Header */}
          <Stack direction="row" spacing={1.25} alignItems="center" justifyContent="center" mb={1}>
            <Box
              sx={{
                width: 38,
                height: 38,
                borderRadius: "7px",
                bgcolor: "primary.main",
                color: "primary.contrastText",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <IconShieldCheck size={22} stroke={2} />
            </Box>
            <Typography variant="h4" fontWeight={700}>
              Modernize
            </Typography>
          </Stack>

          <Typography
            variant="subtitle1"
            color="text.secondary"
            textAlign="center"
            mb={3}
          >
            Sign in to the User Management &amp; RBAC Portal
          </Typography>

          {error ? (
            <Alert severity="error" sx={{ mb: 2.5 }}>
              {error}
            </Alert>
          ) : null}

          <Box component="form" onSubmit={handleSubmit} noValidate>
            <Stack spacing={2.25}>
              <Box>
                <Typography variant="subtitle2" fontWeight={600} mb={0.75}>
                  Email Address
                </Typography>
                <TextField
                  fullWidth
                  type="email"
                  size="small"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                  required
                />
              </Box>

              <Box>
                <Typography variant="subtitle2" fontWeight={600} mb={0.75}>
                  Password
                </Typography>
                <TextField
                  fullWidth
                  size="small"
                  type={showPassword ? "text" : "password"}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                  InputProps={{
                    endAdornment: (
                      <InputAdornment position="end">
                        <IconButton
                          aria-label={showPassword ? "Hide password" : "Show password"}
                          onClick={() => setShowPassword((prev) => !prev)}
                          edge="end"
                          size="small"
                        >
                          {showPassword ? <VisibilityOff fontSize="small" /> : <Visibility fontSize="small" />}
                        </IconButton>
                      </InputAdornment>
                    ),
                  }}
                />
              </Box>

              <Button
                type="submit"
                variant="contained"
                color="primary"
                size="large"
                fullWidth
                disabled={submitting}
                sx={{ py: 1.25 }}
              >
                {submitting ? "Signing in..." : "Sign In"}
              </Button>
            </Stack>
          </Box>

          <Divider sx={{ my: 2.5 }}>
            <Typography variant="body2" color="text.secondary">
              Quick Demo Fill
            </Typography>
          </Divider>

          <Stack direction="row" spacing={1} justifyContent="center" flexWrap="wrap" useFlexGap>
            {DEMO_ACCOUNTS.map((account) => (
              <Chip
                key={account.label}
                label={account.label}
                clickable
                onClick={() => handleDemoFill(account)}
                sx={{
                  bgcolor: "primary.light",
                  color: "primary.main",
                  "&:hover": {
                    bgcolor: "primary.main",
                    color: "#ffffff",
                  },
                }}
              />
            ))}
          </Stack>

          <Stack direction="row" spacing={0.75} justifyContent="center" mt={3}>
            <Typography variant="body1" color="text.secondary">
              New to Modernize?
            </Typography>
            <Typography
              component={Link}
              to="/auth/register"
              variant="body1"
              fontWeight={600}
              color="primary.main"
            >
              Create an account
            </Typography>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
