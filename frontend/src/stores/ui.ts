// Interface preferences (Zustand): light / dark / follow the system.
import { create } from "zustand";
import type { ApiError } from "@/api/errors";

export type Theme = "light" | "dark" | "system";
const KEY = "pt_theme";

function readTheme(): Theme {
  try {
    const t = localStorage.getItem(KEY);
    return t === "light" || t === "dark" ? t : "system";
  } catch {
    return "system";
  }
}

/** Put the "dark" class on <html> when needed. Tailwind's dark: styles key off it. */
export function applyTheme(theme: Theme) {
  const dark = theme === "dark" || (theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
}

interface UiState {
  theme: Theme;
  setTheme: (t: Theme) => void;
  /** The 402 error that opened the "Upgrade your plan" dialog (null = closed). */
  upgradeError: ApiError | null;
  showUpgrade: (e: ApiError) => void;
  hideUpgrade: () => void;
}

export const useUiStore = create<UiState>((set) => ({
  theme: readTheme(),
  upgradeError: null,
  showUpgrade: (upgradeError) => set({ upgradeError }),
  hideUpgrade: () => set({ upgradeError: null }),
  setTheme: (theme) => {
    try {
      localStorage.setItem(KEY, theme);
    } catch {
      /* ignore */
    }
    applyTheme(theme);
    set({ theme });
  },
}));
