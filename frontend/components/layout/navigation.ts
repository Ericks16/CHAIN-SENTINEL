import { FileText, LayoutDashboard, Network, Search, Settings, Eye, type LucideIcon } from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  /** Items not built yet are shown honestly as "Planned" instead of faking content. */
  planned?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  { label: "Overview", href: "/", icon: LayoutDashboard },
  { label: "Investigate", href: "/investigate", icon: Search },
  { label: "Evidence Graph", href: "/evidence-graph", icon: Network },
  { label: "Watchlist", href: "/watchlist", icon: Eye },
  { label: "Reports", href: "/reports", icon: FileText },
  { label: "Settings", href: "/settings", icon: Settings },
];
