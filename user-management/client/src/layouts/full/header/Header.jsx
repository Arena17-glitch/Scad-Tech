import {
  AppBar,
  Badge,
  Box,
  Chip,
  Divider,
  IconButton,
  Menu,
  MenuItem,
  Stack,
  Toolbar,
  Typography,
} from "@mui/material";
import { styled } from "@mui/material/styles";
import { IconBellRinging, IconMenu2 } from "@tabler/icons-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../../context/AuthContext";
import ProfileMenu from "./ProfileMenu";

const AppBarStyled = styled(AppBar)(({ theme }) => ({
  boxShadow: "none",
  background: theme.palette.background.paper,
  justifyContent: "center",
  backdropFilter: "blur(4px)",
  minHeight: 70,
}));

const ToolbarStyled = styled(Toolbar)(({ theme }) => ({
  width: "100%",
  color: theme.palette.text.secondary,
  minHeight: 70,
}));

export default function Header({ toggleMobileSidebar }) {
  const { user, hasPermission } = useAuth();
  const navigate = useNavigate();
  const [notifAnchor, setNotifAnchor] = useState(null);

  return (
    <AppBarStyled position="sticky" color="default">
      <ToolbarStyled>
        <IconButton
          color="inherit"
          aria-label="Open navigation menu"
          onClick={toggleMobileSidebar}
          sx={{
            display: { lg: "none", xs: "inline-flex" },
            mr: 1,
          }}
        >
          <IconMenu2 size={20} />
        </IconButton>

        <IconButton
          size="large"
          aria-label="Show notifications"
          color="inherit"
          onClick={(e) => setNotifAnchor(e.currentTarget)}
        >
          <Badge variant="dot" color="primary">
            <IconBellRinging size={21} stroke={1.5} />
          </Badge>
        </IconButton>

        <Menu
          anchorEl={notifAnchor}
          open={Boolean(notifAnchor)}
          onClose={() => setNotifAnchor(null)}
          PaperProps={{
            sx: {
              width: 280,
              mt: 1,
              p: 1,
              borderRadius: "7px",
              border: "1px solid #E5EAEF",
              boxShadow: "0 9px 17.5px rgba(0,0,0,0.08)",
            },
          }}
        >
          <Box px={1.5} py={1}>
            <Typography variant="subtitle2" fontWeight={700}>
              Workspace Status
            </Typography>
            <Typography variant="caption" color="text.secondary">
              Signed in as {user?.role?.name || "Buyer"} ({user?.permissions?.length || 0} permissions)
            </Typography>
          </Box>
          <Divider sx={{ my: 0.5 }} />
          <MenuItem
            onClick={() => {
              setNotifAnchor(null);
              navigate("/dashboard");
            }}
          >
            View RBAC Dashboard
          </MenuItem>
          {hasPermission("audit.view") && (
            <MenuItem
              onClick={() => {
                setNotifAnchor(null);
                navigate("/audit-logs");
              }}
            >
              Inspect Audit Logs
            </MenuItem>
          )}
        </Menu>

        <Box flexGrow={1} />

        <Stack direction="row" spacing={1.5} alignItems="center">
          <Chip
            label={user?.role?.name || "Buyer"}
            size="small"
            sx={{
              display: { xs: "none", sm: "inline-flex" },
              bgcolor: "primary.light",
              color: "primary.main",
              fontWeight: 600,
            }}
          />
          <ProfileMenu />
        </Stack>
      </ToolbarStyled>
    </AppBarStyled>
  );
}
