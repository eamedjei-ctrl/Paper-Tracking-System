import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend only accepts requests from http://localhost:3000 (CORS),
// so the dev server must always use port 3000.
export default defineConfig({
  plugins: [react()],
  server: { port: 3000, strictPort: true },
  preview: { port: 3000, strictPort: true },
});
