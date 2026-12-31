import { test, expect, type Page, type APIRequestContext } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';

// Live verification test for the deployed public demo.
// Run with: LIVE_BASE_URL=https://auto-documenter.onrender.com npx playwright test -c playwright.live.config.ts
// Not part of the local CI suite (playwright.config.ts uses testDir ./e2e).

const ROOT = join(__dirname, '..', '..');
const SHOTS = join(ROOT, 'docs', 'screenshots');
const venvPython = join(ROOT, 'backend', 'venv', 'Scripts', 'python.exe');
const python = process.env.E2E_PYTHON || (process.platform === 'win32' && existsSync(venvPython) ? venvPython : 'python');
const helper = join(ROOT, 'scripts', 'e2e_helpers.py');
const WORK = join(tmpdir(), `autodoc-live-${Date.now()}`);

const results: Record<string, string> = {};
function record(name: string, detail: string) {
  results[name] = detail;
  console.log(`RESULT ${name}: ${detail}`);
}

async function waitForCompleted(page: Page, timeout = 240_000) {
  await expect(page.getByText('completed', { exact: true }).first()).toBeVisible({ timeout });
}

async function shot(page: Page, name: string) {
  await page.waitForTimeout(800);
  await page.screenshot({ path: join(SHOTS, name), fullPage: false });
  console.log(`SHOT ${name}`);
}

test.describe.configure({ mode: 'serial' });

test('live demo end-to-end verification and screenshots', async ({ page, browser }) => {
  mkdirSync(SHOTS, { recursive: true });
  mkdirSync(WORK, { recursive: true });

  // 1. Landing page and health/version.
  const health = await page.request.get('/api/v1/health');
  expect(health.status()).toBe(200);
  const healthBody = await health.json();
  record('health', JSON.stringify(healthBody));
  const metaRes = await page.request.get('/api/v1/meta');
  const meta = await metaRes.json();
  record('meta', `version=${meta.version} mode=${meta.mode} ai.enabled=${meta.ai.enabled} zip_upload=${meta.limits.zip_upload}`);

  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'Auto Documenter' })).toBeVisible();
  await expect(page.getByText('From source code to living documentation.')).toBeVisible();
  await shot(page, 'landing.png');
  record('landing', 'title, tagline and feature cards visible');

  // 2. Dashboard (empty state), then sample project.
  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { level: 1, name: 'Dashboard' })).toBeVisible();
  record('dashboard-empty', 'heading visible');

  // 3. Import the bundled Python sample through the UI.
  await page.goto('/');
  const jobStart = Date.now();
  await page.getByRole('button', { name: 'Try a sample project' }).click();
  await page.waitForURL(/\/projects\/[0-9a-f-]+$/);
  const projectId = page.url().split('/').pop()!;
  await expect(page.getByRole('heading', { level: 1, name: 'Task Manager (Python)' })).toBeVisible();
  await waitForCompleted(page);
  record('sample-job', `completed in ${((Date.now() - jobStart) / 1000).toFixed(1)}s`);
  await expect(page.getByText('24', { exact: true }).first()).toBeVisible();
  await expect(page.getByRole('cell', { name: 'fastapi', exact: true })).toBeVisible();
  await shot(page, 'project-overview.png');
  record('sample-analysis', '24 symbols, fastapi dependency, overview rendered');

  // Dashboard with a project listed.
  await page.goto('/dashboard');
  await expect(page.getByRole('link', { name: 'Task Manager (Python)' }).first()).toBeVisible();
  await shot(page, 'dashboard.png');
  record('dashboard', 'project listed');
  await page.getByRole('link', { name: 'Task Manager (Python)' }).first().click();
  await page.waitForURL(/\/projects\/[0-9a-f-]+$/);

  // 4. Documentation workspace: preview, search, source references.
  await page.getByRole('link', { name: 'Open documentation' }).click();
  await page.waitForURL(/\/docs$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Task Manager (Python) — Project Overview' })).toBeVisible();
  await expect(page.getByText('Source references: whole repository')).toBeVisible();
  await shot(page, 'documentation-workspace.png');
  await page.getByLabel('Search documentation pages').fill('tasks.py');
  await page.getByRole('button', { name: /app\/services\/tasks\.py/ }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Module: app/services/tasks.py' })).toBeVisible();
  await expect(page.getByText('Source-authored documentation:').first()).toBeVisible();
  await expect(page.getByText('app/services/tasks.py:').first()).toBeVisible();
  record('docs-workspace', 'overview preview, page search and module page with source references');

  // Edit a page manually and check the edited badge and markdown preview.
  await page.getByLabel('Search documentation pages').fill('index');
  await page.getByRole('button', { name: /Project Overview/ }).first().click();
  await page.getByRole('button', { name: 'Edit' }).click();
  await page.getByLabel('Edit page markdown').fill('# Live check manual overview\n\nHand-written content from the live verification.\n');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('Edited manually').first()).toBeVisible();
  await expect(page.getByRole('heading', { level: 1, name: 'Live check manual overview' })).toBeVisible();
  record('manual-edit', 'saved and rendered');

  // Regenerate; the manual edit must be preserved and no source changed.
  await page.getByRole('button', { name: 'Regenerate', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Documentation regenerated', { timeout: 240_000 });
  await expect(page.getByRole('heading', { level: 1, name: 'Live check manual overview' })).toBeVisible();
  record('regenerate', 'manual edit preserved after regeneration');

  // 5. Architecture explorer with real Mermaid render.
  await page.getByRole('link', { name: 'Architecture', exact: true }).click();
  await page.waitForURL(/\/architecture$/);
  await expect(page.getByTestId('mermaid-canvas').locator('svg')).toBeVisible({ timeout: 60_000 });
  await shot(page, 'architecture-explorer.png');
  await page.getByLabel('Diagram').selectOption('api-routes');
  await page.getByLabel('Show Mermaid source').check();
  await expect(page.locator('pre.code-block')).toContainText('GET /tasks');
  const [diagramDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: 'Export .mmd' }).click(),
  ]);
  const mmdPath = join(WORK, 'api-routes.mmd');
  await diagramDownload.saveAs(mmdPath);
  expect(readFileSync(mmdPath, 'utf-8')).toContain('GET /tasks');
  record('architecture', 'Mermaid SVG rendered, api-routes diagram source contains GET /tasks, .mmd downloaded');

  // 6. Health centre.
  await page.getByRole('link', { name: 'Health', exact: true }).click();
  await page.waitForURL(/\/health$/);
  const scoreText = await page.getByTestId('health-score').innerText();
  record('health-score', scoreText.replace(/\s+/g, ' ').trim());
  await expect(page.getByRole('cell', { name: 'Public symbol documentation coverage' })).toBeVisible();
  await expect(page.locator('section.card', { hasText: 'Recommendations' }).first()).toContainText(/delete_task/);
  await shot(page, 'health-centre.png');
  const [healthDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: 'Export JSON' }).click(),
  ]);
  const healthPath = join(WORK, 'health.json');
  await healthDownload.saveAs(healthPath);
  expect(healthDownload.suggestedFilename()).toMatch(/documentation-health\.json$/);
  record('health-report', 'score, metrics, recommendations and JSON download verified');

  // 7. Exports: markdown, mkdocs config, diagrams, health, all, built site.
  const base = `/api/v1/projects/${projectId}`;
  const markdown = await page.request.get(`${base}/export/markdown`);
  expect(markdown.status()).toBe(200);
  const mdPath = join(WORK, 'markdown.zip');
  writeFileSync(mdPath, await markdown.body());
  const configRes = await page.request.get(`${base}/export/mkdocs`);
  expect(configRes.status()).toBe(200);
  const configPath = join(WORK, 'mkdocs.yml');
  writeFileSync(configPath, await configRes.body());
  const buildOut = execFileSync(python, [helper, 'verify-export', mdPath, configPath, join(WORK, 'build')], {
    cwd: ROOT, encoding: 'utf-8', timeout: 240_000,
  });
  expect(buildOut).toContain('BUILD_OK');
  record('mkdocs-strict-build', 'exported Markdown + MkDocs config built with --strict');

  for (const kind of ['diagrams', 'health', 'all']) {
    const res = await page.request.get(`${base}/export/${kind}`);
    expect(res.status(), kind).toBe(200);
    const p = join(WORK, `export-${kind}.bin`);
    writeFileSync(p, await res.body());
    record(`export-${kind}`, `${res.headers()['content-type']} ${(await res.body()).length} bytes`);
  }
  const healthMd = await page.request.get(`${base}/export/health?format=md`);
  expect(healthMd.status()).toBe(200);
  record('export-health-md', `status 200, ${(await healthMd.body()).length} bytes`);

  const siteRes = await page.request.get(`${base}/export/site`);
  expect(siteRes.status()).toBe(200);
  const sitePath = join(WORK, 'site.zip');
  writeFileSync(sitePath, await siteRes.body());
  const zipCheck = execFileSync(python, ['-c',
    'import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); n=z.namelist(); ' +
    'assert "site/index.html" in n, n[:5]; print("SITE_ZIP_OK", len(n), "entries")', sitePath,
  ], { cwd: ROOT, encoding: 'utf-8' });
  record('export-site', zipCheck.trim());

  // 8. Demo restrictions and API hardening.
  const zipRes = await page.request.post('/api/v1/projects/zip', {
    headers: { 'X-Requested-With': 'autodoc' },
    multipart: { file: { name: 'x.zip', mimeType: 'application/zip', buffer: Buffer.from('PK\x03\x04') } },
  });
  expect(zipRes.status()).toBe(403);
  record('zip-demo', `status ${zipRes.status()}: ${(await zipRes.json()).detail.slice(0, 80)}...`);

  const noCsrf = await page.request.post('/api/v1/projects/sample', { data: { sample: 'sample-python' } });
  expect(noCsrf.status()).toBe(403);
  record('csrf', `POST without X-Requested-With -> ${noCsrf.status()}`);

  const badUrl = await page.request.post('/api/v1/projects/github', {
    headers: { 'X-Requested-With': 'autodoc' }, data: { url: 'https://example.com/not-github/repo' },
  });
  expect(badUrl.status()).toBe(400);
  record('invalid-repo-api', `status ${badUrl.status()}: ${(await badUrl.json()).detail}`);

  const badSample = await page.request.post('/api/v1/projects/sample', {
    headers: { 'X-Requested-With': 'autodoc' }, data: { sample: 'does-not-exist' },
  });
  expect(badSample.status()).toBe(400);
  record('invalid-sample', `status ${badSample.status()}`);

  const missingPage = await page.request.get(`${base}/docs/does-not-exist.md`);
  expect(missingPage.status()).toBe(404);
  const missingApi = await page.request.get('/api/v1/projects/not-a-project');
  expect(missingApi.status()).toBe(404);
  const unknownPath = await page.request.get('/this/frontend/route/does/not/exist');
  expect(unknownPath.status()).toBe(200);
  record('error-handling', 'missing doc 404, unknown project 404, SPA fallback 200');

  // UI validation of an invalid repository URL.
  await page.goto('/import');
  await page.getByLabel('Repository URL').fill('https://example.com/not-github/repo');
  await page.getByRole('button', { name: 'Analyze repository' }).click();
  await expect(page.getByRole('alert')).toContainText('https://github.com/owner/repo');
  record('invalid-repo-ui', 'inline validation message shown');

  // 9. Public GitHub repository analysis through the UI (small Python project).
  await page.goto('/import');
  await page.getByLabel('Repository URL').fill('https://github.com/pypa/sampleproject');
  const ghStart = Date.now();
  await page.getByRole('button', { name: 'Analyze repository' }).click();
  await page.waitForURL(/\/projects\/[0-9a-f-]+$/, { timeout: 60_000 });
  const ghId = page.url().split('/').pop()!;
  await waitForCompleted(page, 300_000);
  record('github-import', `pypa/sampleproject completed in ${((Date.now() - ghStart) / 1000).toFixed(1)}s`);
  await page.getByRole('link', { name: 'Open documentation' }).click();
  await page.waitForURL(/\/docs$/);
  await expect(page.locator('article, .markdown, main').first()).toBeVisible();
  record('github-docs', 'documentation workspace opened for imported repository');
  // Remove the imported project to free demo resources.
  const delGh = await page.evaluate(async (id) => {
    const r = await fetch(`/api/v1/projects/${id}`, { method: 'DELETE', headers: { 'X-Requested-With': 'autodoc' } });
    return r.status;
  }, ghId);
  record('delete-github-project', `status ${delGh}`);

  // 10. Theme switching (light and dark).
  await page.goto('/dashboard');
  await page.getByRole('button', { name: 'Switch to dark theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await shot(page, 'landing-dark.png');
  await page.getByRole('button', { name: 'Switch to light theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  record('themes', 'dark and light themes toggled on the live app');

  // 11. Mobile responsiveness (no horizontal overflow).
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'Auto Documenter' })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  record('mobile', `390x844 landing overflow ${overflow}px`);
  expect(overflow).toBeLessThanOrEqual(1);
  await page.goto(`/projects/${projectId}`);
  await expect(page.getByRole('heading', { level: 1, name: 'Task Manager (Python)' })).toBeVisible();
  const overflow2 = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  record('mobile-project', `390x844 project overview overflow ${overflow2}px`);
  expect(overflow2).toBeLessThanOrEqual(1);
  await page.setViewportSize({ width: 1440, height: 900 });

  // 12. Session isolation: a fresh browser context cannot access the project.
  const other = await browser.newContext();
  const otherPage = await other.newPage();
  await otherPage.goto(`/projects/${projectId}`);
  await expect(otherPage.getByRole('alert')).toContainText('Project not found');
  const otherExport = await otherPage.request.get(`${base}/export/all`);
  expect(otherExport.status()).toBe(404);
  const otherDocs = await otherPage.request.get(`${base}/docs`);
  expect(otherDocs.status()).toBe(404);
  await other.close();
  record('session-isolation', 'other session sees Project not found; export and docs return 404');

  // 13. Cleanup: delete the demo project through the UI session and confirm it is gone.
  const delStatus = await page.evaluate(async (id) => {
    const r = await fetch(`/api/v1/projects/${id}`, { method: 'DELETE', headers: { 'X-Requested-With': 'autodoc' } });
    return r.status;
  }, projectId);
  const afterDelete = await page.request.get(base);
  record('cleanup-delete', `DELETE ${delStatus}; GET after delete ${afterDelete.status()}`);
  expect(delStatus).toBe(200);
  expect(afterDelete.status()).toBe(404);

  writeFileSync(join(WORK, 'results.json'), JSON.stringify(results, null, 2));
  console.log(JSON.stringify(results, null, 2));
});
