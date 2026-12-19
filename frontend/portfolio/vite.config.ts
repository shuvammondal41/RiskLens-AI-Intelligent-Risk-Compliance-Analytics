import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Separate HTML and dependency graph. No API proxy, public directory or dotenv.
export default defineConfig({
  root: import.meta.dirname,
  envDir: false,
  publicDir: false,
  plugins: [
    react(),
    tailwindcss(),
    {
      name: 'portfolio-boundary',
      generateBundle(_, bundle) {
        for (const chunk of Object.values(bundle)) {
          if (chunk.type !== 'chunk') continue
          for (const id of Object.keys(chunk.modules)) {
            if (
              id.includes('/frontend/src/') &&
              !/\/frontend\/src\/(components\/ui\/|lib\/(data|utils)\.ts$|index\.css)/.test(id)
            ) {
              this.error('Unexpected portfolio dependency ' + id)
            }
          }
        }
      },
    },
  ],
  resolve: { alias: { '@': fileURLToPath(new URL('../src', import.meta.url)) } },
  build: { outDir: '../portfolio-dist', emptyOutDir: true, modulePreload: false },
})
