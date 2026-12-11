import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// /api is forwarded to Flask so the session cookie stays on this origin.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:5000",
        changeOrigin: true,
      },
    },
  },
});
