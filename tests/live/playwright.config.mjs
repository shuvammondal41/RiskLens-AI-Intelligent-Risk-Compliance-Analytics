import { defineConfig } from '@playwright/test'

export default defineConfig({
  workers: 1,
  use: {
    baseURL: process.env.QA_URL,
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
    viewport: { width: 1440, height: 900 },
    reducedMotion: 'reduce',
  },
})
