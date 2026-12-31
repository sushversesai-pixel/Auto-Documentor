import { test, expect, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';

const ROOT = join(__dirname, '..');
const venvPython = join(ROOT, 'backend', 'venv', 'Scripts', 'python.exe');
const python = process.env.E2E_PYTHON || (process.platform === 'win32' && existsSync(venvPython) ? venvPython : 'python');
const helper = join(ROOT, 'scripts', 'e2e_helpers.py');

function runHelper(...args: string[]): string {
  return execFileSync(python, [helper, ...args], { cwd: ROOT, encoding: 'utf-8' });
}

async function waitForCompleted(page: Page) {
  await expect(page.getByText('completed', { exact: true }).first()).toBeVisible({ timeout: 90_000 });
}

test.describe.configure({ mode: 'serial' });

test('full workflow: sample -> docs -> edit -> modify source -> regenerate -> diagrams -> health -> exports', async ({ page, browser }) => {
  // 1. Open the application.
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'Auto Documenter' })).toBeVisible();
  await expect(page.getByText('From source code to living documentation.')).toBeVisible();

  // 2. Load a bundled sample project (real source files are analyzed).
  await page.getByRole('button', { name: 'Try a sample project' }).click();
  await page.waitForURL(/\/projects\/[0-9a-f-]+$/);
  const projectId = page.url().split('/').pop()!;
  await expect(page.getByRole('heading', { level: 1, name: 'Task Manager (Python)' })).toBeVisible();
  await waitForCompleted(page);

  // 3. Project overview shows real extracted counts.
  await expect(page.getByText('24', { exact: true }).first()).toBeVisible();
  await expect(page.getByRole('cell', { name: 'fastapi', exact: true })).toBeVisible();
  await expect(page.getByText('bundled-sample')).toBeVisible();
  const summaryText = await page.locator('.card', { hasText: 'Last change summary' }).innerText();
  expect(summaryText).toContain('11 added');

  // 4. Documentation workspace: preview, search, source references.
  await page.getByRole('link', { name: 'Open documentation' }).click();
  await page.waitForURL(/\/docs$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Task Manager (Python) — Project Overview' })).toBeVisible();
  await expect(page.getByText('Source references: whole repository')).toBeVisible();
  await page.getByLabel('Search documentation pages').fill('tasks.py');
  await page.getByRole('button', { name: /app\/services\/tasks\.py/ }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Module: app/services/tasks.py' })).toBeVisible();
  await expect(page.getByText('Source-authored documentation:').first()).toBeVisible();
  await expect(page.getByText('app/services/tasks.py:').first()).toBeVisible();
  await page.getByLabel('Search documentation pages').fill('index');

  // 5. Edit a page manually; it is marked as edited.
  await page.getByRole('button', { name: /Project Overview/ }).first().click();
  await page.getByRole('button', { name: 'Edit' }).click();
  await page.getByLabel('Edit page markdown').fill('# E2E manual overview\n\nHand-written content.\n');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('Edited manually').first()).toBeVisible();
  await expect(page.getByRole('heading', { level: 1, name: 'E2E manual overview' })).toBeVisible();

  // 6. Regenerate after a controlled source change; manual edit is kept.
  const tasksFile = join(ROOT, 'e2e-data', 'projects', projectId, 'source', 'app', 'services', 'tasks.py');
  writeFileSync(
    tasksFile,
    readFileSync(tasksFile, 'utf-8') + '\n\ndef e2e_added_function(value):\n    """Function added by the end-to-end test."""\n    return value\n',
    'utf-8',
  );
  await page.getByRole('button', { name: 'Regenerate', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Documentation regenerated', { timeout: 90_000 });
  await expect(page.getByRole('status')).toContainText('1 modified');
  await expect(page.getByRole('status')).toContainText('symbol change');
  // Manual edit survived regeneration.
  await expect(page.getByRole('heading', { level: 1, name: 'E2E manual overview' })).toBeVisible();
  // Changed module page contains the new symbol.
  await page.getByLabel('Search documentation pages').fill('tasks.py');
  await page.getByRole('button', { name: /app\/services\/tasks\.py/ }).click();
  await expect(page.getByText('e2e_added_function').first()).toBeVisible();

  // 7. Overview reflects the regenerated state.
  await page.getByRole('link', { name: 'Overview', exact: true }).click();
  await waitForCompleted(page);
  await expect(page.locator('.card', { hasText: 'Last change summary' })).toContainText('1 modified');

  // 8. Architecture diagrams render from real relationships.
  await page.getByRole('link', { name: 'Architecture', exact: true }).click();
  await page.waitForURL(/\/architecture$/);
  await expect(page.getByTestId('mermaid-canvas').locator('svg')).toBeVisible({ timeout: 30_000 });
  await page.getByLabel('Diagram').selectOption('api-routes');
  await page.getByLabel('Show Mermaid source').check();
  await expect(page.locator('pre.code-block')).toContainText('GET /tasks');
  const [diagramDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: 'Export .mmd' }).click(),
  ]);
  expect(diagramDownload.suggestedFilename()).toBe('api-routes.mmd');

  // 9. Documentation health centre uses real analysis results.
  await page.getByRole('link', { name: 'Health', exact: true }).click();
  await page.waitForURL(/\/health$/);
  const scoreText = await page.getByTestId('health-score').innerText();
  const score = Number(scoreText.split('/')[0].trim());
  expect(score).toBeGreaterThan(0);
  await expect(page.getByRole('cell', { name: 'Public symbol documentation coverage' })).toBeVisible();
  await expect(page.getByText('Documentation health is an indicator of documentation completeness')).toBeVisible();
  await expect(page.locator('section.card', { hasText: 'Recommendations' }).first()).toContainText(/delete_task/);
  const [healthDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: 'Export JSON' }).click(),
  ]);
  expect(healthDownload.suggestedFilename()).toMatch(/documentation-health\.json$/);

  // 10. Export Markdown and MkDocs config, then build the exported MkDocs website strictly.
  const work = join(tmpdir(), `autodoc-e2e-${Date.now()}`);
  mkdirSync(work, { recursive: true });
  await page.getByRole('link', { name: 'Documentation', exact: true }).click();
  const [markdownDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: 'Markdown ZIP' }).click(),
  ]);
  const markdownZip = join(work, 'markdown.zip');
  await markdownDownload.saveAs(markdownZip);
  expect(markdownDownload.suggestedFilename()).toMatch(/markdown\.zip$/);
  const configResponse = await page.request.get(`/api/v1/projects/${projectId}/export/mkdocs`);
  expect(configResponse.ok()).toBeTruthy();
  const configFile = join(work, 'mkdocs.yml');
  writeFileSync(configFile, await configResponse.body());
  const verifyOutput = runHelper('verify-export', markdownZip, configFile, join(work, 'build'));
  expect(verifyOutput).toContain('BUILD_OK');

  // 11. Project isolation: a new browser session cannot see or export the project.
  const otherContext = await browser.newContext();
  const otherPage = await otherContext.newPage();
  await otherPage.goto(`/projects/${projectId}`);
  await expect(otherPage.getByRole('alert')).toContainText('Project not found');
  const otherExport = await otherPage.request.get(`/api/v1/projects/${projectId}/export/all`);
  expect(otherExport.status()).toBe(404);
  const otherDocs = await otherPage.request.get(`/api/v1/projects/${projectId}/docs`);
  expect(otherDocs.status()).toBe(404);
  await otherContext.close();
});

test('invalid repository URL and unsafe archive are rejected, theme switching works', async ({ page }) => {
  // Invalid GitHub URL validation.
  await page.goto('/import');
  await page.getByLabel('Repository URL').fill('https://example.com/not-github/repo');
  await page.getByRole('button', { name: 'Analyze repository' }).click();
  await expect(page.getByRole('alert')).toContainText('https://github.com/owner/repo');

  // Unsafe archive (path traversal) is rejected during processing.
  await page.goto('/import?tab=zip');
  const unsafeZip = join(tmpdir(), `autodoc-unsafe-${Date.now()}.zip`);
  runHelper('unsafe-zip', unsafeZip);
  await page.getByLabel('Archive').setInputFiles(unsafeZip);
  await page.getByRole('button', { name: 'Upload and analyze' }).click();
  await page.waitForURL(/\/projects\/[0-9a-f-]+$/);
  await expect(page.getByRole('alert').first()).toContainText(/path traversal/i, { timeout: 30_000 });

  // Theme switching.
  await page.getByRole('button', { name: 'Switch to light theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.getByRole('button', { name: 'Switch to dark theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('dashboard lists projects and settings page shows product information', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { level: 1, name: 'Dashboard' })).toBeVisible();
  await expect(page.getByText('No projects yet')).toBeVisible();
  // Start a sample from the dashboard, then return to see it listed.
  await page.getByRole('button', { name: 'Sample project' }).click();
  await page.waitForURL(/\/projects\/[0-9a-f-]+$/);
  await waitForCompleted(page);
  await page.goto('/dashboard');
  await expect(page.getByRole('link', { name: 'Task Manager (Python)' })).toBeVisible();
  await page.goto('/settings');
  await expect(page.getByRole('cell', { name: 'Python standard library AST' })).toBeVisible();
  await expect(page.getByText(/Uploaded source code is stored only for this browser session/)).toBeVisible();
});
