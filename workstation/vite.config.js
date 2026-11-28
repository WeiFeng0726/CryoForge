import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5178,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8018" },
    watch: {
      ignored: [
        "**/.venv/**",
        "**/data/**",
        "**/artifacts/**",
        "**/backend/**",
      ],
    },
    fs: {
      strict: true,
      deny: [
        ".env",
        ".env.*",
        "*.{crt,pem}",
        "**/.git/**",
        "**/.venv/**",
        "**/data/**",
        "**/backend/**",
        "**/artifacts/**",
        "**/*.sqlite*",
      ],
    },
  },
  build: { chunkSizeWarningLimit: 2200 },
});
