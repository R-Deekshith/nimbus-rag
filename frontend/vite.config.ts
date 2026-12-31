import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, loadEnv, type ProxyOptions } from "vite";
import react from "@vitejs/plugin-react";

const here = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig(({ mode }) => {
  const projectRoot = path.resolve(here, "..");
  const projectEnv = loadEnv(mode, projectRoot, "");
  const frontendEnv = loadEnv(mode, here, "");
  const target = process.env.NIMBUS_API_TARGET || frontendEnv.NIMBUS_API_TARGET ||
    projectEnv.NIMBUS_API_TARGET || `http://127.0.0.1:${projectEnv.APP_PORT || "8000"}`;
  const apiKey = process.env.NIMBUS_API_KEY || frontendEnv.NIMBUS_API_KEY || projectEnv.APP_API_KEY || "";
  const proxyConfig: ProxyOptions = {
    target,
    changeOrigin: false,
    configure(proxy) {
      proxy.on("proxyReq", (request) => {
        if (apiKey) request.setHeader("X-API-Key", apiKey);
      });
    }
  };
  return {
    root: here,
    plugins: [react()],
    envPrefix: "VITE_",
    server: {
      host: "127.0.0.1",
      port: Number(process.env.NIMBUS_VITE_PORT || 5173),
      strictPort: true,
      proxy: {
        "/health": proxyConfig,
        "/ask": proxyConfig,
        "/sync-drive": proxyConfig,
        "/documents": proxyConfig,
        "/sync-history": proxyConfig
      }
    },
    preview: { host: "127.0.0.1", port: 4173, strictPort: true }
  };
});