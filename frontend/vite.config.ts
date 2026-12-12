import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `npm run dev` only: proxies /api to a backend you run yourself on :8000.
// In Docker the browser talks to nginx, which proxies /api internally.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://localhost:8000" } },
  build: { sourcemap: false },
});
