/// <reference types="vitest" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend only accepts requests from http://localhost:3000 (CORS),
// and invite / reset links point there, so the dev server always uses port 3000.
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": "/src" } }, // so imports can say "@/components/..."
  server: { port: 3000, strictPort: true },
  preview: { port: 3000, strictPort: true },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    exclude: ["e2e/**", "node_modules/**"],
  },
});
