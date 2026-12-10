import {
  Box,
  Chip,
  Drawer,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Stack,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { IconShieldCheck } from "@tabler/icons-react";
import { useMemo } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../../../context/AuthContext";
import Menuitems from "./SidebarItems";

const SIDEBAR_WIDTH = 270;

export default function Sidebar({
  isSidebarOpen,
  isMobileSidebarOpen,
  onSidebarClose,
}) {
  const theme = useTheme();
  const lgUp = useMediaQuery(theme.breakpoints.up("lg"));
  const { pathname } = useLocation();
  const { user, hasPermission } = useAuth();

  const visibleItems = useMemo(() => {
    const filtered = [];
    for (let i = 0; i < Menuitems.length; i += 1) {
      const item = Menuitems[i];
      if (item.navlabel) {
        // Check if any subsequent item before the next navlabel is permitted
        let hasVisibleChild = false;
        for (let j = i + 1; j < Menuitems.length; j += 1) {
          if (Menuitems[j].navlabel) break;
          if (!Menuitems[j].permission || hasPermission(Menuitems[j].permission)) {
            hasVisibleChild = true;
            break;
          }
        }
        if (hasVisibleChild) {
          filtered.push(item);
        }
      } else if (!item.permission || hasPermission(item.permission)) {
        filtered.push(item);
      }
    }
    return filtered;
  }, [hasPermission]);

  const sidebarContent = (
    <Box
      sx={{
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        bgcolor: "background.paper",
      }}
    >
      <Box>
        {/* Brand Logo */}
        <Box
          sx={{
            px: 3,
            py: 2.5,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <Stack
            component={NavLink}
            to="/dashboard"
            direction="row"
            spacing={1.25}
            alignItems="center"
            sx={{ color: "text.primary" }}
          >
            <Box
              sx={{
                width: 36,
                height: 36,
                borderRadius: "7px",
                bgcolor: "primary.main",
                color: "primary.contrastText",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <IconShieldCheck size={20} stroke={2} />
            </Box>
            <Box>
              <Typography variant="h5" fontWeight={700} lineHeight={1.1}>
                Modernize
              </Typography>
              <Typography variant="body2" color="text.secondary" fontSize="11px">
                RBAC Portal
              </Typography>
            </Box>
          </Stack>
          <Chip
            label="v1"
            size="small"
            sx={{
              height: 22,
              fontSize: "11px",
              bgcolor: "primary.light",
              color: "primary.main",
            }}
          />
        </Box>

        {/* Navigation Items */}
        <Box sx={{ px: 2 }}>
          <List sx={{ pt: 0 }}>
            {visibleItems.map((item) => {
              if (item.navlabel) {
                return (
                  <Typography
                    key={item.subheader}
                    variant="caption"
                    sx={{
                      display: "block",
                      fontWeight: 700,
                      fontSize: "11px",
                      letterSpacing: "0.6px",
                      color: "text.primary",
                      mt: 2.5,
                      mb: 1,
                      px: 1.5,
                    }}
                  >
                    {item.subheader}
                  </Typography>
                );
              }

              const Icon = item.icon;
              const isSelected =
                pathname === item.href ||
                (item.href !== "/dashboard" && pathname.startsWith(`${item.href}/`));

              return (
                <ListItemButton
                  key={item.id}
                  component={NavLink}
                  to={item.href}
                  selected={isSelected}
                  onClick={() => {
                    if (!lgUp) onSidebarClose();
                  }}
                  sx={{
                    mb: 0.5,
                    py: 1.1,
                    px: 1.75,
                    borderRadius: "7px",
                    color: isSelected ? "#ffffff" : "text.primary",
                    backgroundColor: isSelected ? "primary.main" : "transparent",
                    "&.Mui-selected": {
                      backgroundColor: "primary.main",
                      color: "#ffffff",
                      "&:hover": {
                        backgroundColor: "primary.dark",
                        color: "#ffffff",
                      },
                    },
                    "&:hover": {
                      backgroundColor: isSelected ? "primary.dark" : "primary.light",
                      color: isSelected ? "#ffffff" : "primary.main",
                      "& .MuiListItemIcon-root": {
                        color: isSelected ? "#ffffff" : "primary.main",
                      },
                    },
                  }}
                >
                  <ListItemIcon
                    sx={{
                      minWidth: 34,
                      color: isSelected ? "#ffffff" : "text.secondary",
                    }}
                  >
                    <Icon size={19} stroke={1.75} />
                  </ListItemIcon>
                  <ListItemText
                    primary={item.title}
                    primaryTypographyProps={{
                      fontSize: "0.875rem",
                      fontWeight: isSelected ? 600 : 500,
                    }}
                  />
                </ListItemButton>
              );
            })}
          </List>
        </Box>
      </Box>

      {/* Bottom User Role Summary */}
      <Box sx={{ p: 2.5 }}>
        <Box
          sx={{
            p: 2,
            borderRadius: "7px",
            bgcolor: "primary.light",
          }}
        >
          <Typography variant="subtitle2" fontWeight={700} color="text.primary" noWrap>
            {user?.full_name || "Signed In"}
          </Typography>
          <Stack direction="row" spacing={1} alignItems="center" mt={0.75}>
            <Chip
              label={user?.role?.name || "User"}
              size="small"
              color="primary"
              sx={{ height: 22, fontSize: "11px" }}
            />
            <Typography variant="body2" color="text.secondary" noWrap>
              {user?.permissions?.length || 0} perms
            </Typography>
          </Stack>
        </Box>
      </Box>
    </Box>
  );

  if (lgUp) {
    return (
      <Box
        sx={{
          width: isSidebarOpen ? SIDEBAR_WIDTH : 0,
          flexShrink: 0,
          transition: theme.transitions.create("width", {
            duration: theme.transitions.duration.shorter,
          }),
        }}
      >
        <Drawer
          anchor="left"
          open={isSidebarOpen}
          variant="permanent"
          PaperProps={{
            sx: {
              width: SIDEBAR_WIDTH,
              boxSizing: "border-box",
              borderRight: `1px solid ${theme.palette.divider}`,
            },
          }}
        >
          {sidebarContent}
        </Drawer>
      </Box>
    );
  }

  return (
    <Drawer
      anchor="left"
      open={isMobileSidebarOpen}
      onClose={onSidebarClose}
      variant="temporary"
      PaperProps={{
        sx: {
          width: SIDEBAR_WIDTH,
          boxShadow: (t) => t.shadows[8],
        },
      }}
    >
      {sidebarContent}
    </Drawer>
  );
}
