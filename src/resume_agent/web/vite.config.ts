import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/applications": "http://127.0.0.1:8000",
      "/runs": "http://127.0.0.1:8000",
      "/master-facts": "http://127.0.0.1:8000",
    },
  },
});