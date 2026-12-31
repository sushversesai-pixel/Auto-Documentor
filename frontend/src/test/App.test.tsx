import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { META, renderApp } from './utils';
import { api } from '../lib/api';

describe('Landing page', () => {
  it('shows product identity, tagline and working entry points', () => {
    renderApp('/');
    expect(screen.getByRole('heading', { level: 1, name: 'Auto Documenter' })).toBeInTheDocument();
    expect(screen.getByText('From source code to living documentation.')).toBeInTheDocument();
    const analyze = screen.getByRole('link', { name: 'Analyze a repository' });
    expect(analyze).toHaveAttribute('href', '/import');
    const github = screen.getAllByRole('link', { name: 'GitHub' })[0];
    expect(github).toHaveAttribute('href', 'https://github.com/sushversesai-pixel/Auto-Documenter');
    expect(screen.getAllByRole('link', { name: 'Documentation' })[0]).toHaveAttribute(
      'href',
      'https://sushversesai-pixel.github.io/Auto-Documentor/',
    );
    expect(screen.getByText('Documentation health')).toBeInTheDocument();
  });
});

describe('Theme switching', () => {
  it('toggles the document theme and stores the choice', async () => {
    const user = userEvent.setup();
    renderApp('/');
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
    await user.click(screen.getByRole('button', { name: 'Switch to light theme' }));
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
    expect(localStorage.getItem('autodoc_theme')).toBe('light');
    await user.click(screen.getByRole('button', { name: 'Switch to dark theme' }));
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
  });
});

describe('API error state', () => {
  it('shows a useful message when the server is unavailable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    const { ApiError } = await import('../lib/api');
    await expect(api.projects()).rejects.toBeInstanceOf(ApiError);
    await expect(api.projects()).rejects.toThrow(/could not be reached/i);
  });
});

describe('Project overview', () => {
  it('shows real project metrics and export actions', async () => {
    const { mockFetch } = await import('./utils');
    const { projectDetail } = await import('./utils');
    mockFetch({ 'GET /api/v1/projects/p1': () => ({ body: projectDetail() }) });
    renderApp('/projects/p1');
    await waitFor(() => expect(screen.getByRole('heading', { level: 1, name: 'Task Manager (Python)' })).toBeInTheDocument());
    expect(screen.getByText('78.3 / 100')).toBeInTheDocument();
    expect(screen.getByText('fastapi')).toBeInTheDocument();
    const fullZip = screen.getByRole('link', { name: 'Full documentation ZIP' });
    expect(fullZip).toHaveAttribute('href', '/api/v1/projects/p1/export/all');
    expect(screen.getByText('bundled-sample')).toBeInTheDocument();
    expect(screen.getByText('11 added, 0 modified, 0 deleted files, full regeneration')).toBeInTheDocument();
  });

  it('shows an error with retry when loading fails', async () => {
    const { mockFetch } = await import('./utils');
    mockFetch({ 'GET /api/v1/projects/p1': () => ({ status: 404, body: { detail: 'Project not found' } }) });
    renderApp('/projects/p1');
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Project not found'));
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  });
});

describe('Settings and help', () => {
  it('shows supported languages, privacy text and saves generation defaults', async () => {
    const user = userEvent.setup();
    const { mockFetch } = await import('./utils');
    mockFetch({ 'GET /api/v1/meta': () => ({ body: META }) });
    renderApp('/settings');
    await waitFor(() => expect(screen.getByText('Python standard library AST')).toBeInTheDocument());
    expect(screen.getByText(/Uploaded source code is stored only for this browser session/)).toBeInTheDocument();
    expect(screen.getByText(/Static analysis does not observe runtime behavior/)).toBeInTheDocument();
    const accent = screen.getByLabelText('Branding accent colour');
    await user.selectOptions(accent, 'indigo');
    await user.click(screen.getByRole('button', { name: 'Save defaults' }));
    expect(screen.getByText('Saved')).toBeInTheDocument();
    const stored = JSON.parse(localStorage.getItem('autodoc_generation_defaults') || '{}');
    expect(stored.accent).toBe('indigo');
  });
});

describe('Dashboard', () => {
  it('shows recent projects, languages and health summary', async () => {
    const { mockFetch } = await import('./utils');
    mockFetch({
      'GET /api/v1/projects': () => ({
        body: [
          {
            id: 'p1', name: 'Task Manager (Python)', source_type: 'sample', source_url: null, revision: 'x', status: 'completed',
            error: null, stats: { symbols: 24 }, health: { score: 78.3, grade: 'good' }, languages: { Python: 8 },
            latest_job: null, created_at: '2026-12-31T10:00:00Z', updated_at: '2026-12-31T10:00:00Z',
          },
        ],
      }),
    });
    renderApp('/dashboard');
    await waitFor(() => expect(screen.getByRole('link', { name: 'Task Manager (Python)' })).toBeInTheDocument());
    expect(screen.getByTestId('stat-projects')).toHaveTextContent('1');
    expect(screen.getByText('Python (8)')).toBeInTheDocument();
    expect(screen.getByTestId('stat-health')).toHaveTextContent('78.3 / 100');
  });

  it('shows an empty state when there are no projects', async () => {
    const { mockFetch } = await import('./utils');
    mockFetch({ 'GET /api/v1/projects': () => ({ body: [] }) });
    renderApp('/dashboard');
    await waitFor(() => expect(screen.getByText('No projects yet')).toBeInTheDocument());
  });
});
