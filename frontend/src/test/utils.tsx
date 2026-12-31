import { render } from '@testing-library/react';
import { vi } from 'vitest';
import App from '../App';
import { ThemeProvider } from '../lib/theme';

export interface MockRoute {
  status?: number;
  body: unknown;
}

type Handler = (init?: RequestInit) => MockRoute | Promise<MockRoute>;

/** Stub global fetch with a map of "METHOD /api/v1/path" handlers. */
export function mockFetch(routes: Record<string, Handler>) {
  const calls: { method: string; url: string; body: any }[] = [];
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = (init?.method || 'GET').toUpperCase();
    let body: any = init?.body;
    if (typeof body === 'string') {
      try {
        body = JSON.parse(body);
      } catch {
        // keep raw
      }
    }
    calls.push({ method, url, body });
    const key = `${method} ${url}`;
    let handler = routes[key];
    if (!handler) {
      const prefix = Object.keys(routes).find((k) => url.startsWith(k.split(' ')[1]));
      if (prefix) handler = routes[prefix];
    }
    if (!handler) {
      return new Response(JSON.stringify({ detail: `No mock for ${key}` }), { status: 404, headers: { 'Content-Type': 'application/json' } });
    }
    const result = await handler(init);
    return new Response(JSON.stringify(result.body), {
      status: result.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    });
  });
  vi.stubGlobal('fetch', fn);
  return { fn, calls };
}

export function renderApp(route = '/') {
  window.history.pushState({}, '', route);
  return render(
    <ThemeProvider>
      <App />
    </ThemeProvider>,
  );
}

export const META = {
  product: 'Auto Documenter',
  tagline: 'From source code to living documentation.',
  version: '2.0.0',
  mode: 'local' as const,
  ai: { enabled: false, provider: 'disabled', model: null, consent_required: true, demo_restricted: false, note: 'AI assistance is optional and disabled by default.' },
  supported_languages: [
    { language: 'Python', support: 'deep', parser: 'Python standard library AST' },
    { language: 'JavaScript', support: 'static', parser: 'Pattern-based static analyzer' },
  ],
  limits: { max_zip_mb: 25, max_uncompressed_mb: 100, max_zip_files: 1500, max_file_kb: 1024, max_files: 4000, analysis_seconds: 60, zip_upload: true },
  privacy: 'Uploaded source code is stored only for this browser session on the server.',
};

export const SAMPLES = [
  { id: 'sample-python', name: 'Task Manager (Python)', description: 'Small Python service.', languages: ['Python'] },
  { id: 'sample-javascript', name: 'Inventory Client (JavaScript)', description: 'Small JS project.', languages: ['JavaScript'] },
];

export const HEALTH = {
  score: 78.3,
  grade: 'good',
  applicable_weight: 0.9,
  coverage: 90,
  metrics: [
    { id: 'symbol_coverage', name: 'Public symbol documentation coverage', weight: 0.3, effective_weight: 0.3333, status: 'measured', score: 75, detail: '3 of 4 public symbols documented.', items: [] },
    { id: 'essential_sections', name: 'Essential documentation sections', weight: 0.2, effective_weight: 0.2222, status: 'measured', score: 100, detail: '5 of 5 present.', items: [] },
    { id: 'params_returns', name: 'Parameter and return documentation', weight: 0.15, effective_weight: 0.1667, status: 'measured', score: 50, detail: '1 of 2 requirements met.', items: [] },
    { id: 'config_docs', name: 'Configuration documentation', weight: 0.1, effective_weight: 0.0, status: 'not_applicable', score: null, detail: 'No environment variable reads were detected.', items: [] },
  ],
  recommendations: [
    { metric: 'symbol_coverage', message: "Public function 'parse_priority' has no docstring.", file: 'app/services/tasks.py', line: 61 },
  ],
  missing_docs: [
    { metric: 'symbol_coverage', message: "Public function 'parse_priority' has no docstring.", file: 'app/services/tasks.py', line: 61 },
  ],
  broken_links: [],
  stale_pages: [],
  methodology: 'Each metric is scored from 0 to 100.',
  disclaimer: 'Documentation health is an indicator of documentation completeness, not proof of code quality, correctness or security.',
};

export const PROJECT = {
  id: 'p1',
  name: 'Task Manager (Python)',
  source_type: 'sample',
  source_url: null,
  revision: 'bundled-sample',
  status: 'completed',
  error: null,
  stats: { total_files: 11, analyzed_files: 8, symbols: 24, classes: 3, functions: 11, methods: 10, routes: 4, dependencies: 3, warnings: 0 },
  health: { score: 78.3, grade: 'good', coverage: 90 },
  languages: { Python: 8 },
  latest_job: null,
  created_at: '2026-12-31T10:00:00Z',
  updated_at: '2026-12-31T10:00:05Z',
  settings: {},
  analysis: {
    languages: { Python: 8 },
    files_by_language: { Python: 8 },
    dependencies: [{ name: 'fastapi', version: '0.111.0', manager: 'pip', source_file: 'requirements.txt', scope: 'runtime' }],
    routes: [{ method: 'GET', path: '/tasks', handler: 'list_tasks', file: 'app/main.py', line: 19, framework: 'fastapi' }],
    config_vars: [{ name: 'TASKS_DB_PATH', file: 'app/config.py', line: 14 }],
    entry_points: [],
    warnings: [],
    test_files: ['tests/test_tasks.py'],
    excluded: {},
    redacted_files: 0,
    analysis_seconds: 0.1,
    files: [
      { path: 'app/main.py', language: 'Python', lines: 40, analyzed: true, parse_status: 'ok', error: null },
      { path: 'app/config.py', language: 'Python', lines: 20, analyzed: true, parse_status: 'ok', error: null },
    ],
    modules: [],
  },
  changes: { summary: '11 added, 0 modified, 0 deleted files, full regeneration' },
  build: { status: 'ok' },
  ai_notes: { used: false, note: 'AI assistance is disabled. Deterministic summaries were used.' },
  manifest_pages: {},
  diagrams_available: ['module-dependencies', 'api-routes'],
  healthDetail: HEALTH,
};

export function projectDetail() {
  return { ...PROJECT, health: HEALTH };
}
