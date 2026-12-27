import { defineConfig, devices } from '@playwright/test';

/**
 * US-50 · End-to-end test of the jury demo against the Docker Compose stack (T-50.1).
 *
 * The stack must already run with the demo seed loaded (see e2e/README.md):
 *   E2E_BASE_URL  the frontend served by Compose (default http://127.0.0.1:8080)
 *   E2E_PASSWORD  the DEMO_SEED_PASSWORD the seed was run with
 */
export default defineConfig({
  testDir: './tests',
  // The demo is one story told in order; each step builds on the previous one.
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: !!process.env.CI,
  timeout: 3 * 60_000,
  expect: { timeout: 10_000 },
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  outputDir: 'test-results',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://127.0.0.1:8080',
    // Times typed into the forms and the times the test computes must use the same clock.
    timezoneId: 'UTC',
    locale: 'en-GB',
    viewport: { width: 1366, height: 900 },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1366, height: 900 } } }],
});
