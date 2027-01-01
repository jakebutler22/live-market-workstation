import { defineConfig } from '@playwright/test'
import { fileURLToPath } from 'node:url'

// webServer cwd differs from the test runner. Resolve the approved local cache
// once so neither local checks nor CI look outside this repository.
process.env.PLAYWRIGHT_BROWSERS_PATH = fileURLToPath(new URL('../.cache/ms-playwright', import.meta.url))

// Opt in to the same built-asset server used by unattended paper runs.
// Default development-server coverage remains available and unchanged.
const preview = process.env.E2E_PREVIEW === '1'

export default defineConfig({
  testDir: './e2e', fullyParallel: false, workers: 1, retries: 0,
  reporter: [['list']], timeout: 30000,
  use: { baseURL: 'http://127.0.0.1:5174', viewport: { width: 1440, height: 900 }, trace: 'retain-on-failure' },
  webServer: [
    { command: '.venv/bin/python -m scripts.browser_server', cwd: '..', url: 'http://127.0.0.1:8123/api/health', reuseExistingServer: false, timeout: 30000 },
    { command: preview ? 'npm run build && npm run preview -- --host 127.0.0.1 --port 5174 --strictPort' : 'npm run dev -- --port 5174', url: 'http://127.0.0.1:5174', reuseExistingServer: false, env: {API_TARGET:'http://127.0.0.1:8123'}, timeout: 30000 },
  ],
})
