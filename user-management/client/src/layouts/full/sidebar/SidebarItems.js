import {
  IconHistory,
  IconLayoutDashboard,
  IconShieldLock,
  IconUserCircle,
  IconUsers,
} from "@tabler/icons-react";

const Menuitems = [
  {
    navlabel: true,
    subheader: "HOME",
  },
  {
    id: "dashboard",
    title: "Dashboard",
    icon: IconLayoutDashboard,
    href: "/dashboard",
    permission: null,
  },
  {
    navlabel: true,
    subheader: "MANAGEMENT",
  },
  {
    id: "users",
    title: "Users",
    icon: IconUsers,
    href: "/users",
    permission: "users.view",
  },
  {
    id: "roles",
    title: "Roles & Permissions",
    icon: IconShieldLock,
    href: "/roles",
    permission: "roles.view",
  },
  {
    id: "audit-logs",
    title: "Audit Logs",
    icon: IconHistory,
    href: "/audit-logs",
    permission: "audit.view",
  },
  {
    navlabel: true,
    subheader: "ACCOUNT",
  },
  {
    id: "profile",
    title: "My Profile",
    icon: IconUserCircle,
    href: "/profile",
    permission: null,
  },
];

export default Menuitems;
