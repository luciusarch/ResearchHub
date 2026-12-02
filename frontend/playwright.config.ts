import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 32_000,
  reporter: 'list',
  outputDir: process.env.RH014_TEST_OUTPUT ?? 'test-results',
  use: {
    browserName: 'chromium',
    baseURL: process.env.RH014_BASE_URL,
    viewport: { width: 1440, height: 900 },
    trace: 'off',
    video: 'off',
    screenshot: 'off',
    launchOptions: process.env.RH014_CHROMIUM
      ? { executablePath: process.env.RH014_CHROMIUM }
      : undefined,
  },
})
