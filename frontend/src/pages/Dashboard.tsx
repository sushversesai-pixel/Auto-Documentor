import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, ApiError, type ProjectSummary } from '../lib/api';
import { toApiSettings, loadGenerationDefaults } from '../lib/settings';
import { EmptyState, ErrorBox, Loading, ScorePill, StatusBadge } from '../components/ui';

function languageSummary(langs?: Record<string, number>): string {
  const entries = Object.entries(langs || {});
  if (!entries.length) return 'no supported languages';
  return entries.map(([name, count]) => `${name} (${count})`).join(', ');
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busySample, setBusySample] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const rows = await api.projects();
      setProjects(rows);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not load projects.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const active = projects.some((p) => ['pending', 'analyzing'].includes(p.status) || ['pending', 'running'].includes(p.latest_job?.status || ''));
    if (!active) return;
    const timer = window.setInterval(() => void load(), 2500);
    return () => window.clearInterval(timer);
  }, [projects, load]);

  const trySample = async () => {
    setBusySample(true);
    setError(null);
    try {
      const res = await api.importSample('sample-python', toApiSettings(loadGenerationDefaults()));
      navigate(`/projects/${res.project_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not start the sample project.');
    } finally {
      setBusySample(false);
    }
  };

  const remove = async (project: ProjectSummary) => {
    if (!window.confirm(`Delete "${project.name}"? Its stored source, documentation and generated site will be removed.`)) return;
    setDeleting(project.id);
    setError(null);
    try {
      await api.deleteProject(project.id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not delete the project.');
    } finally {
      setDeleting(null);
    }
  };

  const completed = projects.filter((p) => p.status === 'completed');
  const averageHealth = completed.length
    ? Math.round((completed.filter((p) => p.health?.score !== null && p.health?.score !== undefined).reduce((sum, p) => sum + (p.health.score || 0), 0) / Math.max(1, completed.filter((p) => p.health?.score !== null && p.health?.score !== undefined).length)) * 10) / 10
    : null;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Dashboard</h1>
          <p className="muted">Recent projects for this browser session, analysis status and documentation health.</p>
        </div>
        <div className="actions">
          <Link to="/import" className="btn btn-primary">Import repository</Link>
          <Link to="/import?tab=zip" className="btn btn-secondary">Upload archive</Link>
          <button type="button" className="btn btn-secondary" onClick={trySample} disabled={busySample}>
            {busySample ? 'Starting...' : 'Sample project'}
          </button>
        </div>
      </div>

      {error && <ErrorBox message={error} onRetry={() => void load()} />}

      <div className="stat-row">
        <div className="card stat">
          <span className="stat-label">Projects</span>
          <span className="stat-value" data-testid="stat-projects">{projects.length}</span>
        </div>
        <div className="card stat">
          <span className="stat-label">Completed</span>
          <span className="stat-value">{completed.length}</span>
        </div>
        <div className="card stat">
          <span className="stat-label">Average documentation health</span>
          <span className="stat-value" data-testid="stat-health">{averageHealth === null ? '—' : `${averageHealth} / 100`}</span>
        </div>
      </div>

      <section className="card">
        <div className="card-header">
          <h2>Recent projects</h2>
          <button type="button" className="btn btn-ghost btn-small" onClick={() => void load()}>Refresh</button>
        </div>
        {loading ? (
          <Loading label="Loading projects..." />
        ) : projects.length === 0 ? (
          <EmptyState title="No projects yet">
            Import a public GitHub repository, upload a ZIP archive in local mode, or analyze a bundled sample project.
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Status</th>
                  <th>Languages</th>
                  <th>Symbols</th>
                  <th>Documentation health</th>
                  <th aria-label="Actions" />
                </tr>
              </thead>
              <tbody>
                {projects.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <Link to={`/projects/${p.id}`} className="strong-link">{p.name}</Link>
                      <div className="small muted">
                        {p.source_type}
                        {p.created_at ? ` · ${new Date(p.created_at).toLocaleString()}` : ''}
                      </div>
                    </td>
                    <td>
                      <StatusBadge status={p.status} />
                      {p.latest_job && ['pending', 'running'].includes(p.latest_job.status) && (
                        <div className="small muted">{p.latest_job.progress}% · {p.latest_job.step}</div>
                      )}
                      {p.error && <div className="small danger-text">{p.error}</div>}
                    </td>
                    <td className="small">{languageSummary(p.languages)}</td>
                    <td>{p.stats?.symbols ?? '—'}</td>
                    <td><ScorePill health={p.health} /></td>
                    <td className="row-actions">
                      <Link to={`/projects/${p.id}`} className="btn btn-small">Open</Link>
                      <button type="button" className="btn btn-small btn-danger" disabled={deleting === p.id} onClick={() => void remove(p)}>
                        {deleting === p.id ? 'Deleting...' : 'Delete'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
