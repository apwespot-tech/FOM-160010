import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  plugins: [vue()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    // в Docker на Windows без опроса файлов не работает автообновление
    watch: { usePolling: true },
    proxy: {
      "/api": "http://backend:8000",
      "/media": "http://backend:8000",
    },
  },
});
