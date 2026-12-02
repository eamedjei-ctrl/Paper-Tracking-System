// Stand-in for pages that a later website phase builds.
import { Construction } from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { Card, CardContent } from "@/components/ui/card";

export default function ComingSoonPage({ title, description, phase }: { title: string; description: string; phase: number }) {
  return (
    <>
      <PageHeader title={title} description={description} />
      <Card>
        <CardContent className="grid justify-items-center gap-3 p-10 text-center">
          <Construction className="size-10 text-muted-foreground" aria-hidden="true" />
          <p className="font-medium">This page arrives in website phase {phase}.</p>
          <p className="max-w-md text-sm text-muted-foreground">
            Sign-in, the menu and the layout are ready. The screens behind this menu item are built in a later step.
          </p>
        </CardContent>
      </Card>
    </>
  );
}
