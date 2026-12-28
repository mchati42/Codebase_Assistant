import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    allowedHosts: [".trycloudflare.com", "localhost", "127.0.0.1"],
    proxy: {
      "/health": "http://127.0.0.1:8000",
      "/about": "http://127.0.0.1:8000",
      "/auth": "http://127.0.0.1:8000",
      "/repositories": "http://127.0.0.1:8000",
      "/chat": "http://127.0.0.1:8000",
      "/conversations": "http://127.0.0.1:8000",
    },
  },
});
