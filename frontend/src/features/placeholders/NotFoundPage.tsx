import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";

export default function NotFoundPage() {
  return (
    <div className="grid flex-1 place-items-center gap-4 p-10 text-center">
      <div className="space-y-3">
        <p className="text-5xl font-bold text-muted-foreground">404</p>
        <p>That page doesn't exist.</p>
        <Button asChild variant="outline"><Link to="/">Go home</Link></Button>
      </div>
    </div>
  );
}
