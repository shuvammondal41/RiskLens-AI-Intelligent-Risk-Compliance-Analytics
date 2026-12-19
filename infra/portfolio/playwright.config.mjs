import { defineConfig } from '@playwright/test'
import { fileURLToPath } from 'node:url'
const baseURL = 'http://127.0.0.1:4186'
export default defineConfig({
  testDir: '.',
  testMatch: 'demo.spec.mjs',
  webServer: {
    cwd: fileURLToPath(new URL('../../', import.meta.url)),
    command: 'node infra/portfolio/preview.mjs',
    url: baseURL,
    timeout: 15000,
  },
  use: { baseURL, channel: process.env.PLAYWRIGHT_CHANNEL || undefined, serviceWorkers: 'block' },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1440, height: 900 } } },
    { name: 'mobile', use: { viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true } },
  ],
})
