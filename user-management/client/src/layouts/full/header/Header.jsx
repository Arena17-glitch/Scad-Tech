import { AppBar, Box, Chip, IconButton, Stack, Toolbar, Typography } from "@mui/material";
import { styled } from "@mui/material/styles";
import { IconMenu2 } from "@tabler/icons-react";
import { useAuth } from "../../../context/AuthContext";
import ProfileMenu from "./ProfileMenu";

const AppBarStyled = styled(AppBar)(({ theme }) => ({
  boxShadow: "none",
  background: "rgba(255, 255, 255, 0.92)",
  justifyContent: "center",
  backdropFilter: "blur(6px)",
  borderBottom: `1px solid ${theme.palette.divider}`,
  minHeight: 70,
}));

const ToolbarStyled = styled(Toolbar)(({ theme }) => ({
  width: "100%",
  color: theme.palette.text.secondary,
  minHeight: 70,
}));

export default function Header({ toggleMobileSidebar }) {
  const { user } = useAuth();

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
          <IconMenu2 size={22} />
        </IconButton>

        <Box sx={{ display: { xs: "none", sm: "block" } }}>
          <Typography variant="subtitle2" color="text.secondary" fontWeight={500}>
            User Management &amp; RBAC Platform
          </Typography>
        </Box>

        <Box flexGrow={1} />

        <Stack direction="row" spacing={1.5} alignItems="center">
          <Chip
            label={`Role: ${user?.role?.name || "User"}`}
            size="small"
            sx={{
              display: { xs: "none", sm: "inline-flex" },
              bgcolor: "secondary.light",
              color: "secondary.dark",
              fontWeight: 600,
            }}
          />
          <ProfileMenu />
        </Stack>
      </ToolbarStyled>
    </AppBarStyled>
  );
}
