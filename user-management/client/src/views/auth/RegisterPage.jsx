import { Visibility, VisibilityOff } from "@mui/icons-material";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  IconButton,
  InputAdornment,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { IconShieldCheck } from "@tabler/icons-react";
import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { getApiErrorMessage } from "../../api/client";
import { useAuth } from "../../context/AuthContext";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function RegisterPage() {
  const { register, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    department: "",
    password: "",
    confirm_password: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  const handleChange = (field) => (e) => {
    setForm((prev) => ({ ...prev, [field]: e.target.value }));
  };

  const validate = () => {
    if (!form.full_name.trim()) {
      return "Full name is required.";
    }
    if (!EMAIL_PATTERN.test(form.email.trim())) {
      return "Please enter a valid email address.";
    }
    if (form.password.length < 8) {
      return "Password must be at least 8 characters long.";
    }
    if (form.password !== form.confirm_password) {
      return "Passwords do not match.";
    }
    return "";
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const validationError = validate();
    if (validationError) {
      setError(validationError);
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      await register({
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        department: form.department.trim(),
        password: form.password,
        confirm_password: form.confirm_password,
      });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, "Registration failed. Please check your details."));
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
      <Card sx={{ width: "100%", maxWidth: 480, p: { xs: 1, sm: 2 } }} elevation={0}>
        <CardContent>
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
            Create your account to get started
          </Typography>

          {error ? (
            <Alert severity="error" sx={{ mb: 2.5 }}>
              {error}
            </Alert>
          ) : null}

          <Box component="form" onSubmit={handleSubmit} noValidate>
            <Stack spacing={2}>
              <Box>
                <Typography variant="subtitle2" fontWeight={600} mb={0.75}>
                  Full Name
                </Typography>
                <TextField
                  fullWidth
                  size="small"
                  placeholder="Rohan Verma"
                  value={form.full_name}
                  onChange={handleChange("full_name")}
                  autoComplete="name"
                  required
                />
              </Box>

              <Box>
                <Typography variant="subtitle2" fontWeight={600} mb={0.75}>
                  Email Address
                </Typography>
                <TextField
                  fullWidth
                  type="email"
                  size="small"
                  placeholder="you@example.com"
                  value={form.email}
                  onChange={handleChange("email")}
                  autoComplete="email"
                  required
                />
              </Box>

              <Box>
                <Typography variant="subtitle2" fontWeight={600} mb={0.75}>
                  Department
                </Typography>
                <TextField
                  fullWidth
                  size="small"
                  placeholder="Engineering, Operations, Design..."
                  value={form.department}
                  onChange={handleChange("department")}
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
                  placeholder="Minimum 8 characters"
                  value={form.password}
                  onChange={handleChange("password")}
                  autoComplete="new-password"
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

              <Box>
                <Typography variant="subtitle2" fontWeight={600} mb={0.75}>
                  Confirm Password
                </Typography>
                <TextField
                  fullWidth
                  size="small"
                  type={showPassword ? "text" : "password"}
                  placeholder="Re-enter your password"
                  value={form.confirm_password}
                  onChange={handleChange("confirm_password")}
                  autoComplete="new-password"
                  required
                />
              </Box>

              <Button
                type="submit"
                variant="contained"
                color="primary"
                size="large"
                fullWidth
                disabled={submitting}
                sx={{ py: 1.25, mt: 0.5 }}
              >
                {submitting ? "Creating account..." : "Sign Up"}
              </Button>
            </Stack>
          </Box>

          <Stack direction="row" spacing={0.75} justifyContent="center" mt={3}>
            <Typography variant="body1" color="text.secondary">
              Already have an account?
            </Typography>
            <Typography
              component={Link}
              to="/auth/login"
              variant="body1"
              fontWeight={600}
              color="primary.main"
            >
              Sign In
            </Typography>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
