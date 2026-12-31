import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { HEALTH, mockFetch, renderApp } from './utils';

vi.mock('mermaid', () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn(async () => ({ svg: '<svg data-testid="mock-mermaid"></svg>' })),
  },
}));

const PAGES = {
  pages: [
    { path: 'index.md', title: 'Task Manager — Project Overview', edited: false, generated: true, size: 500 },
    { path: 'reference/modules.md', title: 'Module Reference', edited: false, generated: true, size: 300 },
    { path: 'documentation-health.md', title: 'Documentation Health', edited: true, generated: false, size: 400 },
  ],
  count: 3,
};

const INDEX_DOC = {
  path: 'index.md',
  content: '# Task Manager — Project Overview\n\nSee [Architecture](architecture.md).\n\n```mermaid\nflowchart LR\n  m0["A"] --> m1["B"]\n```\n\n<script>alert(1)</script>',
  edited: false,
  generated: true,
  sources: ['*'],
};

describe('Documentation workspace', () => {
  it('lists pages, renders markdown safely and searches pages', async () => {
    const user = userEvent.setup();
    const { calls } = mockFetch({
      'GET /api/v1/projects/p1/docs': () => ({ body: PAGES }),
      'GET /api/v1/projects/p1/docs/index.md': () => ({ body: INDEX_DOC }),
      'GET /api/v1/projects/p1/job': () => ({ body: { id: 'j', project_id: 'p1', kind: 'regenerate', status: 'completed', progress: 100, step: 'Completed', error: null, result: { changes: { summary: '1 modified file' } }, created_at: null, started_at: null, finished_at: null } }),
    });
    renderApp('/projects/p1/docs');
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Task Manager — Project Overview' })).toBeInTheDocument());
    expect(screen.getByText('Generated')).toBeInTheDocument();
    // Raw HTML in generated markdown is shown as text, not executed as markup.
    expect(document.querySelector('.markdown-body script')).toBeNull();
    // Mermaid block renders in the preview.
    await waitFor(() => expect(screen.getByTestId('mermaid-canvas')).toBeInTheDocument());
    expect(screen.getByRole('link', { name: 'Markdown ZIP' })).toHaveAttribute('href', '/api/v1/projects/p1/export/markdown');
    expect(calls.some((c) => c.url === '/api/v1/projects/p1/docs/index.md')).toBe(true);

    await user.type(screen.getByLabelText('Search documentation pages'), 'reference');
    expect(screen.queryByRole('button', { name: /Task Manager — Project Overview/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Module Reference/ })).toBeInTheDocument();
  });

  it('marks a page as edited manually after saving', async () => {
    const user = userEvent.setup();
    let savedContent = INDEX_DOC.content;
    const { calls } = mockFetch({
      'GET /api/v1/projects/p1/docs': () => ({ body: PAGES }),
      'GET /api/v1/projects/p1/docs/index.md': () => ({ body: { ...INDEX_DOC, content: savedContent, edited: savedContent !== INDEX_DOC.content } }),
      'PUT /api/v1/projects/p1/docs/index.md': (init) => {
        savedContent = JSON.parse(String(init?.body)).content;
        return { body: { path: 'index.md', saved: true } };
      },
    });
    renderApp('/projects/p1/docs');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Edit' })).toBeInTheDocument());
    await user.click(screen.getByRole('button', { name: 'Edit' }));
    const editor = screen.getByLabelText('Edit page markdown');
    await user.clear(editor);
    await user.type(editor, '# My manual page');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(screen.getByText('Edited manually')).toBeInTheDocument());
    expect(calls.find((c) => c.method === 'PUT')?.body).toEqual({ content: '# My manual page' });
  });

  it('starts regeneration and reports the change summary', async () => {
    const user = userEvent.setup();
    let jobCalls = 0;
    mockFetch({
      'GET /api/v1/projects/p1/docs': () => ({ body: PAGES }),
      'GET /api/v1/projects/p1/docs/index.md': () => ({ body: INDEX_DOC }),
      'POST /api/v1/projects/p1/regenerate': () => ({
        status: 202,
        body: { project_id: 'p1', job: { id: 'j2', project_id: 'p1', kind: 'regenerate', status: 'running', progress: 35, step: 'Analyzing source code', error: null, result: null, created_at: null, started_at: null, finished_at: null } },
      }),
      'GET /api/v1/projects/p1/job': () => {
        jobCalls += 1;
        return {
          body: {
            id: 'j2', project_id: 'p1', kind: 'regenerate', status: 'completed', progress: 100, step: 'Completed', error: null,
            result: { changes: { summary: '1 modified file, 1 symbol change' } }, created_at: null, started_at: null, finished_at: null,
          },
        };
      },
    });
    renderApp('/projects/p1/docs');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Regenerate' })).toBeInTheDocument());
    await user.click(screen.getByRole('button', { name: 'Regenerate' }));
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Documentation regenerated. 1 modified file, 1 symbol change'), { timeout: 4000 });
    expect(jobCalls).toBeGreaterThan(0);
  });
});

describe('Documentation health centre', () => {
  it('displays the score, metric breakdown, not-applicable handling and recommendations', async () => {
    const { mockFetch } = await import('./utils');
    const { projectDetail } = await import('./utils');
    mockFetch({ 'GET /api/v1/projects/p1': () => ({ body: { ...projectDetail(), health: HEALTH } }) });
    renderApp('/projects/p1/health');
    await waitFor(() => expect(screen.getByTestId('health-score')).toHaveTextContent('78.3'));
    expect(screen.getByText('not applicable')).toBeInTheDocument();
    expect(screen.getByText('not applied')).toBeInTheDocument();
    expect(screen.getAllByText(/parse_priority/).length).toBeGreaterThan(0);
    expect(screen.getByRole('link', { name: 'Export JSON' })).toHaveAttribute('href', '/api/v1/projects/p1/export/health?format=json');
    expect(screen.getByRole('link', { name: 'Export Markdown' })).toHaveAttribute('href', '/api/v1/projects/p1/export/health?format=md');
    expect(screen.getByText(/not proof of code quality/)).toBeInTheDocument();
  });
});

describe('Architecture explorer', () => {
  it('shows diagrams, Mermaid source and export link', async () => {
    const user = userEvent.setup();
    const { mockFetch } = await import('./utils');
    mockFetch({
      'GET /api/v1/projects/p1/architecture': () => ({
        body: {
          diagrams: {
            'module-dependencies': 'flowchart LR\n  m0["app/main.py"] --> m1["app/config.py"]',
            'api-routes': 'flowchart LR\n  m0["GET /tasks"] --> m1["list_tasks"]',
          },
          available: ['module-dependencies', 'api-routes'],
        },
      }),
    });
    renderApp('/projects/p1/architecture');
    await waitFor(() => expect(screen.getByTestId('mermaid-canvas')).toBeInTheDocument());
    expect(screen.getByRole('link', { name: 'Export .mmd' })).toHaveAttribute('href', '/api/v1/projects/p1/diagrams/module-dependencies');
    await user.click(screen.getByLabelText('Show Mermaid source'));
    expect(screen.getByLabelText('Mermaid source')).toHaveTextContent('app/main.py');
    await user.selectOptions(screen.getByLabelText('Diagram'), 'api-routes');
    await waitFor(() => expect(screen.getByLabelText('Mermaid source')).toHaveTextContent('GET /tasks'));
  });

  it('shows an empty state when no relationships were found', async () => {
    const { mockFetch } = await import('./utils');
    mockFetch({ 'GET /api/v1/projects/p1/architecture': () => ({ body: { diagrams: {}, available: [] } }) });
    renderApp('/projects/p1/architecture');
    await waitFor(() => expect(screen.getByText('No architecture diagrams')).toBeInTheDocument());
  });
});
