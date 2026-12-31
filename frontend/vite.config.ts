import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The browser only ever talks to this site, and /api is passed on to Django.
// That gives the browser one origin, so no CORS settings are needed.
const proxy = {
  "/api": { target: process.env.API_URL ?? "http://127.0.0.1:8000", changeOrigin: true },
};

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, strictPort: true, proxy },
  // The security policy allows fonts only from this site, so none may be written into the CSS as data.
  build: { assetsInlineLimit: (file) => (file.endsWith(".woff2") ? false : undefined) },
  preview: { port: 4173, strictPort: true, proxy },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["src/test/setup.ts"],
    restoreMocks: true,
  },
});
