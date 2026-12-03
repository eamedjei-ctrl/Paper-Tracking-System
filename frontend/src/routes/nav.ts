// The app's menu. `min` = lowest role that sees it; `phase` = website phase that builds the page.
import {
  Bell,
  Building2,
  CreditCard,
  FileText,
  Inbox,
  LayoutDashboard,
  ScanLine,
  ScrollText,
  Settings,
  Users,
  type LucideIcon,
} from "lucide-react";
import type { Role } from "@/types";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  min?: Role;
  phase: number;
  description: string;
  /** Shown in the phone's bottom bar (the rest go under "More"). */
  mobile?: boolean;
  /** Not in the desktop sidebar (reached from the header instead). */
  hideInSidebar?: boolean;
}

export const NAV: NavItem[] = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, phase: 2, mobile: true, description: "Summary cards, your desk and charts." },
  { to: "/documents", label: "Documents", icon: FileText, phase: 2, mobile: true, description: "Search, filter and register documents." },
  { to: "/inbox", label: "Inbox", icon: Inbox, phase: 3, mobile: true, description: "Confirm documents sent to you." },
  { to: "/scan", label: "Scan", icon: ScanLine, phase: 4, mobile: true, hideInSidebar: true, description: "Scan a QR label with your camera." },
  { to: "/notifications", label: "Notifications", icon: Bell, phase: 4, hideInSidebar: true, description: "Everything that needs your attention." },
  { to: "/departments", label: "Departments", icon: Building2, min: "admin", phase: 5, description: "Registry, Finance, HR…" },
  { to: "/users", label: "Users", icon: Users, min: "admin", phase: 5, description: "People, roles and invitations." },
  { to: "/audit", label: "Audit log", icon: ScrollText, min: "admin", phase: 5, description: "Who did what, and when." },
  { to: "/settings", label: "Settings", icon: Settings, phase: 5, description: "Your profile, password and organization." },
  { to: "/billing", label: "Billing", icon: CreditCard, min: "owner", phase: 6, description: "Your plan, usage and payments." },
];
