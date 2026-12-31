import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { META, SAMPLES, mockFetch, projectDetail, renderApp } from './utils';

const SAMPLE_JOB = {
  project_id: 'p-new',
  job: { id: 'j1', project_id: 'p-new', kind: 'process', status: 'pending', progress: 0, step: 'Queued', error: null, result: null, created_at: null, started_at: null, finished_at: null },
};

describe('Repository import', () => {
  it('validates a GitHub URL before submitting', async () => {
    const user = userEvent.setup();
    const { calls } = mockFetch({
      'GET /api/v1/meta': () => ({ body: META }),
      'GET /api/v1/samples': () => ({ body: SAMPLES }),
    });
    renderApp('/import');
    await user.type(screen.getByLabelText('Repository URL'), 'https://example.com/foo/bar');
    await user.click(screen.getByRole('button', { name: 'Analyze repository' }));
    expect(screen.getByRole('alert')).toHaveTextContent('https://github.com/owner/repo');
    expect(calls.some((c) => c.method === 'POST')).toBe(false);
  });

  it('submits a valid public GitHub repository and opens the project', async () => {
    const user = userEvent.setup();
    const { calls } = mockFetch({
      'GET /api/v1/meta': () => ({ body: META }),
      'GET /api/v1/samples': () => ({ body: SAMPLES }),
      'POST /api/v1/projects/github': () => ({ status: 202, body: SAMPLE_JOB }),
      'GET /api/v1/projects/p-new': () => ({ body: { ...projectDetail(), id: 'p-new', name: 'demo-repo' } }),
    });
    renderApp('/import');
    await user.type(screen.getByLabelText('Repository URL'), 'https://github.com/owner/demo-repo');
    await user.type(screen.getByLabelText('Branch or commit (optional)'), 'main');
    await user.click(screen.getByRole('button', { name: 'Analyze repository' }));
    await waitFor(() => expect(screen.getByRole('heading', { level: 1, name: 'demo-repo' })).toBeInTheDocument());
    const post = calls.find((c) => c.method === 'POST');
    expect(post?.url).toBe('/api/v1/projects/github');
    expect(post?.body).toMatchObject({ url: 'https://github.com/owner/demo-repo', ref: 'main' });
    expect(post?.body.settings.use_ai).toBe(false);
  });

  it('starts a bundled sample project from the sample tab', async () => {
    const user = userEvent.setup();
    const { calls } = mockFetch({
      'GET /api/v1/meta': () => ({ body: META }),
      'GET /api/v1/samples': () => ({ body: SAMPLES }),
      'POST /api/v1/projects/sample': () => ({ status: 202, body: SAMPLE_JOB }),
      'GET /api/v1/projects/p-new': () => ({ body: { ...projectDetail(), id: 'p-new', name: 'Task Manager (Python)' } }),
    });
    renderApp('/import?tab=sample');
    await waitFor(() => expect(screen.getByText('Inventory Client (JavaScript)')).toBeInTheDocument());
    const buttons = screen.getAllByRole('button', { name: 'Analyze sample' });
    await user.click(buttons[0]);
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/v1/projects/sample')).toBe(true));
    expect(calls.find((c) => c.method === 'POST')?.body).toMatchObject({ sample: 'sample-python' });
  });

  it('rejects non-zip files and shows the demo restriction for ZIP uploads', async () => {
    const user = userEvent.setup();
    mockFetch({
      'GET /api/v1/meta': () => ({ body: META }),
      'GET /api/v1/samples': () => ({ body: SAMPLES }),
    });
    renderApp('/import?tab=zip');
    await waitFor(() => expect(screen.getByLabelText('Archive')).toBeInTheDocument());
    await user.click(screen.getByRole('button', { name: 'Upload and analyze' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a .zip archive first.');
  });

  it('explains the public demo restriction when ZIP upload is disabled', async () => {
    mockFetch({
      'GET /api/v1/meta': () => ({ body: { ...META, mode: 'demo', limits: { ...META.limits, zip_upload: false } } }),
      'GET /api/v1/samples': () => ({ body: SAMPLES }),
    });
    renderApp('/import?tab=zip');
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('ZIP upload is disabled in public demo mode'));
    expect(screen.getByRole('button', { name: 'Upload and analyze' })).toBeDisabled();
  });

  it('shows server validation errors from the API', async () => {
    const user = userEvent.setup();
    mockFetch({
      'GET /api/v1/meta': () => ({ body: META }),
      'GET /api/v1/samples': () => ({ body: SAMPLES }),
      'POST /api/v1/projects/github': () => ({ status: 404, body: { detail: 'Repository not found. Only public repositories can be imported.' } }),
    });
    renderApp('/import');
    await user.type(screen.getByLabelText('Repository URL'), 'https://github.com/owner/missing');
    await user.click(screen.getByRole('button', { name: 'Analyze repository' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Repository not found'));
  });
});
