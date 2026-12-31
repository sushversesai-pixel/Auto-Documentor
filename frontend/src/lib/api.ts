export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export interface Metric {
  id: string;
  name: string;
  weight: number;
  effective_weight: number;
  status: 'measured' | 'not_applicable';
  score: number | null;
  detail: string;
  items: Record<string, any>[];
}

export interface Health {
  score: number | null;
  grade: string;
  applicable_weight: number;
  coverage: number;
  metrics: Metric[];
  recommendations: { metric: string; message: string; file?: string; line?: number }[];
  missing_docs: { message: string; file?: string; line?: number }[];
  broken_links: { page?: string; target?: string; message: string }[];
  stale_pages: string[];
  methodology: string;
  disclaimer: string;
}

export interface Job {
  id: string;
  project_id: string;
  kind: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  step: string;
  error: string | null;
  result: Record<string, any> | null;
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface ProjectSummary {
  id: string;
  name: string;
  source_type: string;
  source_url: string | null;
  revision: string | null;
  status: string;
  error: string | null;
  stats: Record<string, any>;
  health: { score: number | null; grade?: string; coverage?: number };
  languages?: Record<string, number>;
  latest_job?: Job | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ProjectDetail extends ProjectSummary {
  settings: Record<string, any>;
  analysis: {
    languages: Record<string, number>;
    files_by_language: Record<string, number>;
    dependencies: { name: string; version: string | null; manager: string; source_file: string; scope: string }[];
    routes: { method: string; path: string; handler: string; file: string; line: number; framework: string }[];
    config_vars: { name: string; file: string; line: number }[];
    entry_points: Record<string, any>[];
    warnings: string[];
    test_files: string[];
    excluded: Record<string, number>;
    redacted_files: number;
    analysis_seconds: number | null;
    files: { path: string; language: string; lines: number; analyzed: boolean; parse_status: string; error: string | null }[];
    modules: { path: string; language: string; module: string; lines: number; symbol_count: number; route_count: number; parse_status: string }[];
  };
  health: Health;
  changes: Record<string, any>;
  build: { status?: string; error?: string };
  ai_notes: { used?: boolean; note?: string };
  manifest_pages: Record<string, { edited?: boolean; generated?: boolean; sources?: string[] }>;
  diagrams_available: string[];
  latest_job: Job | null;
}

export interface Meta {
  product: string;
  tagline: string;
  version: string;
  mode: 'local' | 'demo';
  ai: { enabled: boolean; provider: string; model: string | null; consent_required: boolean; demo_restricted: boolean; note: string };
  supported_languages: { language: string; support: string; parser: string }[];
  limits: {
    max_zip_mb: number;
    max_uncompressed_mb: number;
    max_zip_files: number;
    max_file_kb: number;
    max_files: number;
    analysis_seconds: number;
    zip_upload: boolean;
  };
  privacy: string;
}

export interface SampleInfo {
  id: string;
  name: string;
  description: string;
  languages: string[];
}

export interface PageInfo {
  path: string;
  title: string;
  edited: boolean;
  generated: boolean;
  size: number;
}

export interface PageContent {
  path: string;
  content: string;
  edited: boolean;
  generated: boolean;
  sources: string[];
}

export interface GenSettings {
  excludes?: string[];
  overwrite?: boolean;
  theme?: 'light' | 'dark';
  accent?: string;
  build_site?: boolean;
  max_diagram_nodes?: number;
  use_ai?: boolean;
  ai_consent?: boolean;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { 'X-Requested-With': 'autodoc' };
  if (options.body && !(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      credentials: 'include',
      ...options,
      headers: { ...headers, ...(options.headers as Record<string, string> | undefined) },
    });
  } catch {
    throw new ApiError('The server could not be reached. Check that the backend is running.', 0);
  }
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (typeof data.detail === 'string') detail = data.detail;
      else if (Array.isArray(data.detail)) detail = data.detail.map((d: any) => d.msg || '').join('; ');
    } catch {
      // Keep the generic message.
    }
    throw new ApiError(detail, response.status);
  }
  return (await response.json()) as T;
}

export const api = {
  meta: () => request<Meta>('/meta'),
  samples: () => request<SampleInfo[]>('/samples'),
  health: () => request<{ status: string; version: string; mode: string }>('/health'),
  projects: () => request<ProjectSummary[]>('/projects'),
  project: (id: string) => request<ProjectDetail>(`/projects/${encodeURIComponent(id)}`),
  job: (id: string) => request<Job>(`/projects/${encodeURIComponent(id)}/job`),
  docs: (id: string) => request<{ pages: PageInfo[]; count: number }>(`/projects/${encodeURIComponent(id)}/docs`),
  doc: (id: string, page: string) => request<PageContent>(`/projects/${encodeURIComponent(id)}/docs/${page}`),
  saveDoc: (id: string, page: string, content: string) =>
    request<{ path: string; saved: boolean }>(`/projects/${encodeURIComponent(id)}/docs/${page}`, {
      method: 'PUT',
      body: JSON.stringify({ content }),
    }),
  regenerate: (id: string, overwrite: boolean, settings?: Partial<GenSettings>) =>
    request<{ project_id: string; job: Job }>(`/projects/${encodeURIComponent(id)}/regenerate`, {
      method: 'POST',
      body: JSON.stringify({ overwrite, settings }),
    }),
  architecture: (id: string) =>
    request<{ diagrams: Record<string, string>; available: string[] }>(`/projects/${encodeURIComponent(id)}/architecture`),
  deleteProject: (id: string) =>
    request<{ deleted: string }>(`/projects/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  importGithub: (url: string, ref: string | undefined, settings: GenSettings) =>
    request<{ project_id: string; job: Job }>('/projects/github', {
      method: 'POST',
      body: JSON.stringify({ url, ref: ref || null, settings }),
    }),
  importSample: (sample: string, settings: GenSettings) =>
    request<{ project_id: string; job: Job }>('/projects/sample', {
      method: 'POST',
      body: JSON.stringify({ sample, settings }),
    }),
  importZip: (file: File, settings: GenSettings) => {
    const form = new FormData();
    form.append('file', file);
    form.append('settings', JSON.stringify(settings));
    return request<{ project_id: string; job: Job }>('/projects/zip', { method: 'POST', body: form });
  },
  exportUrl: (id: string, kind: string, format?: string) =>
    `/api/v1/projects/${encodeURIComponent(id)}/export/${kind}${format ? `?format=${format}` : ''}`,
  diagramUrl: (id: string, name: string) =>
    `/api/v1/projects/${encodeURIComponent(id)}/diagrams/${encodeURIComponent(name)}`,
};
