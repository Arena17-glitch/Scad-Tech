import { Box, Stack, Typography } from "@mui/material";
import { Link } from "react-router-dom";

export default function ModernizeLogo({ to = "/dashboard", showSubtitle = false }) {
  return (
    <Stack
      component={Link}
      to={to}
      direction="row"
      spacing={1.25}
      alignItems="center"
      sx={{ color: "text.primary", textDecoration: "none" }}
    >
      <Box
        component="svg"
        width={34}
        height={34}
        viewBox="0 0 36 36"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        sx={{ flexShrink: 0 }}
      >
        <path
          d="M17.6 3.5L5.2 10.6C3.9 11.4 3.1 12.8 3.1 14.3V24.9C3.1 26.5 4.9 27.5 6.3 26.6L16.5 20.3V5.2C16.5 4.1 17 3.8 17.6 3.5Z"
          fill="#5D87FF"
        />
        <path
          d="M18.4 3.5L30.8 10.6C32.1 11.4 32.9 12.8 32.9 14.3V24.9C32.9 26.5 31.1 27.5 29.7 26.6L19.5 20.3V5.2C19.5 4.1 19 3.8 18.4 3.5Z"
          fill="#49BEFF"
        />
        <path
          d="M18 19.2L7.4 25.8C6.3 26.5 6.4 28.2 7.6 28.8L16.3 33.1C17.4 33.6 18.6 33.6 19.7 33.1L28.4 28.8C29.6 28.2 29.7 26.5 28.6 25.8L18 19.2Z"
          fill="#5D87FF"
          fillOpacity="0.88"
        />
      </Box>
      <Box>
        <Typography variant="h4" fontWeight={700} lineHeight={1.1} letterSpacing="-0.3px">
          Modernize
        </Typography>
        {showSubtitle ? (
          <Typography variant="caption" color="text.secondary" display="block" lineHeight={1.2}>
            User &amp; RBAC Admin
          </Typography>
        ) : null}
      </Box>
    </Stack>
  );
}
