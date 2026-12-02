import { Toaster as Sonner } from "sonner";
import { useUiStore } from "@/stores/ui";

type ToasterProps = React.ComponentProps<typeof Sonner>;

/** Toast messages ("Saved", errors from the backend...). Call toast("...") from "sonner" anywhere. */
const Toaster = (props: ToasterProps) => {
  const theme = useUiStore((s) => s.theme);
  return (
    <Sonner
      theme={theme}
      className="toaster group"
      position="top-center"
      toastOptions={{
        classNames: {
          toast: "group toast group-[.toaster]:bg-background group-[.toaster]:text-foreground group-[.toaster]:border-border group-[.toaster]:shadow-lg",
          description: "group-[.toast]:text-muted-foreground",
          actionButton: "group-[.toast]:bg-primary group-[.toast]:text-primary-foreground",
          cancelButton: "group-[.toast]:bg-muted group-[.toast]:text-muted-foreground",
        },
      }}
      {...props}
    />
  );
};

export { Toaster };
