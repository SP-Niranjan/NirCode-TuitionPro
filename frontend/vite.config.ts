import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'

const proxy = { target: 'http://127.0.0.1:8000' }

export default defineConfig(({ command, mode }) => {
  const origin = loadEnv(mode, '.', 'VITE_API_ORIGIN').VITE_API_ORIGIN
  if (command === 'build' && origin) {
    const parsed = URL.canParse(origin) ? new URL(origin) : undefined
    if (!parsed || parsed.protocol !== 'https:' || ![parsed.origin, parsed.origin + '/'].includes(origin)) {
      throw new Error('VITE_API_ORIGIN must be an HTTPS origin without credentials or a path.')
    }
  }
  return {
    envPrefix: [],
    define: { 'import.meta.env.VITE_API_ORIGIN': JSON.stringify(origin ?? '') },
    plugins: [react(), tailwind()],
    server: { port: 5173, strictPort: true, proxy: { '/api': proxy, '/admin': proxy, '/static': proxy } },
  }
})
