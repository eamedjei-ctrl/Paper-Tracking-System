// Puts the app together: data cache, toasts, theme, session restore, and the router.
import { useEffect } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "react-router-dom";
import { restoreSession } from "@/api/auth";
import { Toaster } from "@/components/ui/sonner";
import { queryClient } from "@/lib/queryClient";
import { router } from "@/routes";
import { applyTheme, useUiStore } from "@/stores/ui";

export default function App() {
  const theme = useUiStore((s) => s.theme);

  // Follow the device's light/dark setting live when theme is "system".
  useEffect(() => {
    applyTheme(theme);
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => applyTheme(useUiStore.getState().theme);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [theme]);

  // On first load, try to continue the previous session.
  useEffect(() => {
    restoreSession();
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
      <Toaster />
    </QueryClientProvider>
  );
}
