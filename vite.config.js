import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
// Mnemo demo dashboard. Runs entirely in-browser against a local memory-core
// (VITE_MEMORY_URL, default http://localhost:8090). No external runtime deps —
// keeps the "zero egress" story honest.
export default defineConfig({
    plugins: [react()],
    server: {
        port: 5173,
        host: true,
    },
});
