import { Box } from "@mui/material";
import { Outlet } from "react-router-dom";

export default function BlankLayout() {
  return (
    <Box
      sx={{
        minHeight: "100vh",
        width: "100%",
        background:
          "radial-gradient(circle at 15% 15%, rgba(93, 135, 255, 0.10), transparent 45%), radial-gradient(circle at 85% 85%, rgba(73, 190, 255, 0.12), transparent 45%), #F8FAFC",
      }}
    >
      <Outlet />
    </Box>
  );
}
