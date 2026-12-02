// Temporary home page. The full landing page (features, pricing, FAQ) comes in website phase 8.
import { ArrowRight, CheckCircle2, FileText, Search, Send } from "lucide-react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";

const STEPS = [
  { icon: FileText, title: "Register", text: "Every paper document gets a tracking number like KIDO-2026-0001." },
  { icon: Send, title: "Transfer & acknowledge", text: "Hand it over; the receiver confirms they have it." },
  { icon: Search, title: "Track", text: "Always know who holds it, where, and for how long." },
];

export default function LandingPage() {
  return (
    <div className="container flex flex-1 flex-col items-center justify-center gap-10 py-12 text-center">
      <div className="max-w-2xl space-y-4">
        <h1 className="text-3xl font-bold tracking-tight sm:text-5xl">Never lose track of a paper document again.</h1>
        <p className="text-lg text-muted-foreground">
          Paper Tracker shows who holds every letter, file and memo in your organization — and how long it has been there.
        </p>
        <div className="flex flex-col justify-center gap-3 sm:flex-row">
          <Button asChild size="lg">
            <Link to="/signup">Start 14-day free trial <ArrowRight /></Link>
          </Button>
          <Button asChild size="lg" variant="outline">
            <Link to="/login">Sign in</Link>
          </Button>
        </div>
      </div>
      <ol className="grid w-full max-w-3xl gap-4 text-left sm:grid-cols-3">
        {STEPS.map(({ icon: Icon, title, text }) => (
          <li key={title} className="rounded-lg border bg-card p-5">
            <Icon className="mb-3 size-6 text-primary" aria-hidden="true" />
            <p className="font-semibold">{title}</p>
            <p className="text-sm text-muted-foreground">{text}</p>
          </li>
        ))}
      </ol>
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <CheckCircle2 className="size-4 text-primary" aria-hidden="true" /> No card needed for the trial.
      </p>
    </div>
  );
}
