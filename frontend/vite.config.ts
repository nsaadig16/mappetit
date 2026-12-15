import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development Vite forwards /api to the backend, the same as nginx does in Docker.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": { target: "http://localhost:8000", rewrite: (path) => path.replace(/^\/api/, "") },
    },
  },
});
