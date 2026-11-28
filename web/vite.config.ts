import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the app server (uvicorn, port 8000) answers /api and serves Neo4j's Browser
// at /neo4j/<graph>/browser/; the dev server forwards both, so the page and the framed
// Browser share one origin, as they do when the app server serves the built files.
const server = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': server, '/neo4j': server },
  },
})
