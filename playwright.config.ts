import { defineConfig } from '@playwright/test';
import { existsSync } from 'node:fs';
import { join } from 'node:path';

const ROOT = __dirname;
const PORT = Number(process.env.AUTODOC_E2E_PORT || 8055);
const venvPython = join(ROOT, 'backend', 'venv', 'Scripts', 'python.exe');
const defaultPython = process.platform === 'win32' && existsSync(venvPython) ? venvPython : 'python';
const python = process.env.E2E_PYTHON || defaultPython;

export default defineConfig({
  testDir: './e2e',
  timeout: 180_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    headless: true,
    viewport: { width: 1280, height: 900 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: {
    command: `"${python}" scripts/e2e_server.py --clean`,
    url: `http://127.0.0.1:${PORT}/api/v1/health`,
    reuseExistingServer: false,
    timeout: 90_000,
    env: { ...process.env, AUTODOC_E2E_PORT: String(PORT) },
  },
});
