import { defineConfig } from '@playwright/test';

const baseURL = process.env.LIVE_BASE_URL || 'https://auto-documenter.onrender.com';

export default defineConfig({
  testDir: './scripts/live',
  timeout: 600_000,
  expect: { timeout: 30_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL,
    headless: true,
    viewport: { width: 1440, height: 900 },
    screenshot: 'only-on-failure',
    trace: 'off',
  },
});
