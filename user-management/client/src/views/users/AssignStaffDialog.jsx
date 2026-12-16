import { useEffect, useMemo, useState } from "react";
import {
  Alert,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  MenuItem,
  Stack,
  TextField,
} from "@mui/material";
import { assignStaffWithOtpApi, sendOtpApi } from "../../api/auth.api";
import { getApiErrorMessage } from "../../api/client";

export default function AssignStaffDialog({ open, onClose, onAssigned, roles = [] }) {
  const staffRoles = useMemo(
    () => roles.filter((role) => role.slug !== "buyer"),
    [roles]
  );

  const [email, setEmail] = useState("");
  const [roleId, setRoleId] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  useEffect(() => {
    if (!open) return;
    setEmail("");
    setRoleId(staffRoles[0]?.id ?? "");
    setFullName("");
    setPhone("");
    setOtp("");
    setOtpSent(false);
    setError("");
    setInfo("");
  }, [open, staffRoles]);

  const handleClose = () => {
    if (submitting) return;
    onClose();
  };

  const handleSendOtp = async () => {
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setError("Staff email is required.");
      return;
    }
    if (!roleId) {
      setError("Please select a Staff role.");
      return;
    }

    setSubmitting(true);
    setError("");
    setInfo("");
    try {
      await sendOtpApi({ email: trimmedEmail, purpose: "staff_assign" });
      setOtpSent(true);
      setInfo(`Verification OTP sent to ${trimmedEmail}. Ask the user for the code to confirm.`);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to send verification OTP."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleAssignSubmit = async (event) => {
    event.preventDefault();
    if (otp.trim().length !== 6) {
      setError("Please enter the 6-digit OTP sent to the staff member's email.");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      const result = await assignStaffWithOtpApi({
        email: email.trim(),
        otp: otp.trim(),
        role_id: roleId,
        full_name: fullName.trim(),
        phone: phone.trim(),
      });
      onAssigned?.(result.message || "Staff role assigned successfully.");
      onClose();
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to verify OTP and assign staff role."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onClose={handleClose} fullWidth maxWidth="sm">
      <DialogTitle>Assign Staff Role (Email OTP Verification)</DialogTitle>
      <form onSubmit={handleAssignSubmit}>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            {error ? <Alert severity="error">{error}</Alert> : null}
            {info ? <Alert severity="info">{info}</Alert> : null}

            <TextField
              fullWidth
              required
              type="email"
              size="small"
              label="Staff Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={otpSent}
            />

            <TextField
              fullWidth
              select
              required
              size="small"
              label="Staff Role"
              value={roleId}
              onChange={(e) => setRoleId(e.target.value)}
            >
              {staffRoles.map((role) => (
                <MenuItem key={role.id} value={role.id}>
                  {role.name}
                </MenuItem>
              ))}
            </TextField>

            <TextField
              fullWidth
              size="small"
              label="Full Name (optional for existing users)"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />

            <TextField
              fullWidth
              size="small"
              label="Phone (optional)"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />

            {!otpSent ? (
              <Button
                variant="outlined"
                onClick={handleSendOtp}
                disabled={submitting}
                startIcon={submitting ? <CircularProgress size={16} /> : null}
              >
                {submitting ? "Sending OTP..." : "Send OTP to Staff Email"}
              </Button>
            ) : (
              <>
                <TextField
                  fullWidth
                  required
                  size="small"
                  label="6-Digit OTP"
                  inputProps={{ maxLength: 6 }}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value)}
                />
                <Button
                  size="small"
                  onClick={handleSendOtp}
                  disabled={submitting}
                  sx={{ alignSelf: "flex-start" }}
                >
                  Resend OTP
                </Button>
              </>
            )}
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={handleClose} disabled={submitting}>
            Cancel
          </Button>
          {otpSent ? (
            <Button
              type="submit"
              variant="contained"
              disabled={submitting}
              startIcon={submitting ? <CircularProgress size={16} color="inherit" /> : null}
            >
              {submitting ? "Assigning..." : "Confirm OTP & Assign Role"}
            </Button>
          ) : null}
        </DialogActions>
      </form>
    </Dialog>
  );
}
