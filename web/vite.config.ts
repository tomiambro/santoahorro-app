import os from "node:os";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const apiProxyTarget = process.env.VITE_API_PROXY_TARGET ?? "http://localhost:8000";

const extraAllowedHosts = (process.env.VITE_ALLOWED_HOSTS ?? "")
  .split(",")
  .map((host) => host.trim())
  .filter(Boolean);

const hostName = os.hostname().trim();
const shortHostName = hostName.split(".")[0];

const allowedHosts: true | string[] =
  extraAllowedHosts.includes("*") || extraAllowedHosts.includes("true")
    ? true
    : Array.from(
        new Set([
          ".ts.net",
          ".local",
          ".lan",
          ".home",
          ".home.arpa",
          ...(hostName ? [hostName] : []),
          ...(shortHostName ? [shortHostName] : []),
          ...extraAllowedHosts,
        ]),
      );

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: 5173,
    allowedHosts,
    proxy: {
      "/api": {
        target: apiProxyTarget,
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: true,
    port: 4173,
    allowedHosts,
    proxy: {
      "/api": {
        target: apiProxyTarget,
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test-setup.ts",
  },
});
