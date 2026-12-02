import { fileURLToPath, URL } from "node:url";

import { reactRouter } from "@react-router/dev/vite";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");

  return {
    build: {
      target: "baseline-widely-available",
    },
    plugins: [tailwindcss(), reactRouter()],
    resolve: {
      alias: {
        "@": fileURLToPath(new URL("./app", import.meta.url)),
        "@generated": fileURLToPath(new URL("./generated", import.meta.url)),
      },
    },
    server: {
      // Reachable from a phone on the same network or tailnet.
      host: true,
      // Next to the backend's 8765; Vite's default 5173 is often taken.
      port: 8766,
      strictPort: true,
      proxy: {
        "/api": env["LEVOIT_API_URL"] ?? "http://127.0.0.1:8765",
      },
    },
  };
});
