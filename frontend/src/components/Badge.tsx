import type { ReactNode } from "react";
import type { BadgeColor } from "../utils";

// A small rounded label, e.g. <Badge color="green">Active</Badge>
export function Badge({ color = "", children }: { color?: BadgeColor; children: ReactNode }) {
  return <span className={`badge ${color}`.trim()}>{children}</span>;
}
