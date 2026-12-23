import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";

// En développement, tout passe par atelier.py (python atelier.py --sans-navigateur), comme en vrai.
const ATELIER = process.env.ATELIER_URL ?? "http://127.0.0.1:8100";

export default defineConfig({
  server: {
    port: 8083,
    proxy: Object.fromEntries(["/api", "/images", "/llm", "/conteur", "/moteurs/"].map((p) => [p, { target: ATELIER, changeOrigin: true }])),
  },
  plugins: [react()],
});
