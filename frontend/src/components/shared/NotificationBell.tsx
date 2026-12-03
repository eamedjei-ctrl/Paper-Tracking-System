// Placeholder bell: the live notifications list arrives in website phase 4.
import { Bell } from "lucide-react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";

export function NotificationBell() {
  return (
    <Button variant="ghost" size="icon" asChild>
      <Link to="/notifications" aria-label="Notifications"><Bell /></Link>
    </Button>
  );
}
