import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, ApiError, type ProjectDetail } from '../lib/api';
import { ErrorBox, KeyValue, Loading, ProgressBar, ScorePill, StatusBadge } from '../components/ui';

const POLL_STATUSES = ['pending', 'analyzing', 'running'];

export default function ProjectOverview() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [overwrite, setOverwrite] = useState(false);
  const timer = useRef<number | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await api.project(id);
      setProject(data);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not load the project.');
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const job = project?.latest_job;
    const active = project && (POLL_STATUSES.includes(project.status) || (job && ['pending', 'running'].includes(job.status)));
    if (!active) return;
    timer.current = window.setInterval(() => void load(), 1200);
    return () => {
      if (timer.current) window.clearInterval(timer.current);
    };
  }, [project, load]);

  const regenerate = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.regenerate(id, overwrite);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not start regeneration.');
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!project) return;
    if (!window.confirm(`Delete "${project.name}"? Its stored source, documentation and generated site will be removed.`)) return;
    try {
      await api.deleteProject(id);
      navigate('/dashboard');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not delete the project.');
    }
  };

  if (!project && !error) return <Loading label="Loading project..." />;
  if (!project) return <ErrorBox message={error || 'Project not found.'} onRetry={() => void load()} />;

  const a = project.analysis;
  const job = project.latest_job;
  const activeJob = job && ['pending', 'running'].includes(job.status);
  const files = a?.files || [];
  const analyzedCount = files.filter((f) => f.analyzed).length;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>{project.name}</h1>
          <p className="muted">
            <StatusBadge status={project.status} />{' '}
            {project.source_type === 'github' && project.source_url ? (
              <a href={project.source_url} target="_blank" rel="noopener noreferrer" className="small">{project.source_url}</a>
            ) : (
              <span className="small">{project.source_type === 'sample' ? 'Bundled sample project' : 'Uploaded ZIP archive'}</span>
            )}
          </p>
        </div>
        <div className="actions">
          <label className="checkbox small">
            <input type="checkbox" checked={overwrite} onChange={(e) => setOverwrite(e.target.checked)} />
            Overwrite manual edits
          </label>
          <button type="button" className="btn btn-primary" onClick={() => void regenerate()} disabled={busy || Boolean(activeJob)}>
            {activeJob ? 'Processing...' : busy ? 'Starting...' : 'Regenerate'}
          </button>
          <Link to={`/projects/${id}/docs`} className="btn btn-secondary">Open documentation</Link>
          <button type="button" className="btn btn-danger" onClick={() => void remove()} disabled={Boolean(activeJob)}>Delete</button>
        </div>
      </div>

      {error && <ErrorBox message={error} onRetry={() => void load()} />}
      {project.error && <ErrorBox message={project.error} />}

      {job && (activeJob || job.status === 'failed') && (
        <section className="card">
          <div className="card-header">
            <h2>{job.kind === 'regenerate' ? 'Regenerating documentation' : 'Processing repository'}</h2>
            <StatusBadge status={job.status} />
          </div>
          {activeJob ? <ProgressBar value={job.progress} label={`${job.progress}% · ${job.step}`} /> : <ErrorBox message={job.error || 'The job failed.'} />}
        </section>
      )}

      {project.status === 'completed' && (
        <>
          <div className="stat-row">
            <div className="card stat">
              <span className="stat-label">Documentation health</span>
              <span className="stat-value"><ScorePill health={project.health} /></span>
              <span className="small muted">{project.health?.grade} · applicable weight {project.health?.coverage}%</span>
            </div>
            <div className="card stat">
              <span className="stat-label">Source files</span>
              <span className="stat-value">{analyzedCount} / {a?.files?.length ?? 0}</span>
              <span className="small muted">analyzed / discovered</span>
            </div>
            <div className="card stat">
              <span className="stat-label">Symbols</span>
              <span className="stat-value">{project.stats?.symbols ?? 0}</span>
              <span className="small muted">{project.stats?.classes ?? 0} classes · {project.stats?.functions ?? 0} functions · {project.stats?.methods ?? 0} methods</span>
            </div>
            <div className="card stat">
              <span className="stat-label">API routes</span>
              <span className="stat-value">{project.stats?.routes ?? 0}</span>
              <span className="small muted">{project.stats?.dependencies ?? 0} dependencies</span>
            </div>
          </div>

          <div className="two-col">
            <section className="card">
              <h2>Repository information</h2>
              <KeyValue label="Source revision">{project.revision || 'not recorded'}</KeyValue>
              <KeyValue label="Analysis time">{a?.analysis_seconds ?? '—'} s</KeyValue>
              <KeyValue label="Languages">
                {Object.entries(a?.languages || {}).map(([lang, count]) => `${lang} (${count})`).join(', ') || 'none supported'}
              </KeyValue>
              <KeyValue label="Build status">{project.build?.status || 'not available'}</KeyValue>
              <KeyValue label="Redacted files">{a?.redacted_files ?? 0}</KeyValue>
              <KeyValue label="AI assistance">{project.ai_notes?.note || 'not used'}</KeyValue>
              {project.changes?.summary && <KeyValue label="Last change summary">{project.changes.summary}</KeyValue>}
              {project.build?.status === 'failed' && <p className="small danger-text">Site build failed: {project.build.error?.slice(0, 300)}</p>}
            </section>

            <section className="card">
              <h2>Quick links</h2>
              <div className="link-list">
                <Link to={`/projects/${id}/docs`}>Documentation workspace</Link>
                <Link to={`/projects/${id}/architecture`}>Architecture diagrams</Link>
                <Link to={`/projects/${id}/health`}>Documentation health centre</Link>
              </div>
              <h3>Export</h3>
              <div className="link-list">
                <a href={api.exportUrl(id, 'all')}>Full documentation ZIP</a>
                <a href={api.exportUrl(id, 'markdown')}>Markdown ZIP</a>
                <a href={api.exportUrl(id, 'mkdocs')}>MkDocs configuration</a>
                <a href={api.exportUrl(id, 'site')}>Built website ZIP</a>
                <a href={api.exportUrl(id, 'health')}>Health report (JSON)</a>
              </div>
            </section>
          </div>

          <section className="card">
            <h2>Dependencies ({a?.dependencies?.length ?? 0})</h2>
            {a?.dependencies?.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Package</th><th>Version</th><th>Manager</th><th>Scope</th><th>Manifest</th></tr>
                  </thead>
                  <tbody>
                    {a.dependencies.slice(0, 60).map((d, i) => (
                      <tr key={`${d.name}-${d.manager}-${i}`}>
                        <td>{d.name}</td>
                        <td>{d.version || 'not pinned'}</td>
                        <td>{d.manager}</td>
                        <td>{d.scope}</td>
                        <td className="mono small">{d.source_file}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="muted">No dependency manifests were found.</p>
            )}
            {(a?.dependencies?.length ?? 0) > 60 && <p className="small muted">Showing 60 of {a?.dependencies?.length} dependencies.</p>}
          </section>

          <div className="two-col">
            <section className="card">
              <h2>Analysis warnings ({a?.warnings?.length ?? 0})</h2>
              {a?.warnings?.length ? (
                <ul className="list">
                  {a.warnings.slice(0, 30).map((w, i) => <li key={i}>{w}</li>)}
                </ul>
              ) : (
                <p className="muted">No warnings.</p>
              )}
            </section>
            <section className="card">
              <h2>API routes ({a?.routes?.length ?? 0})</h2>
              {a?.routes?.length ? (
                <ul className="list mono small">
                  {a.routes.slice(0, 20).map((r, i) => (
                    <li key={i}>{r.method} {r.path} → {r.handler} ({r.file}:{r.line})</li>
                  ))}
                </ul>
              ) : (
                <p className="muted">No API routes were detected.</p>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
