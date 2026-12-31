import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { api, ApiError, type ProjectDetail } from '../lib/api';
import { ErrorBox, Loading } from '../components/ui';

export default function Health() {
  const { id = '' } = useParams();
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.project(id)
      .then((data) => {
        setProject(data);
        setError(null);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Could not load documentation health.'));
  }, [id]);

  if (!project && !error) return <Loading label="Loading documentation health..." />;
  if (!project) return <ErrorBox message={error || 'Project not found.'} />;

  const health = project.health;
  if (!health || !health.metrics) {
    return <ErrorBox message="Documentation health is not available for this project yet." />;
  }

  const missingDocs = health.missing_docs || [];
  const brokenLinks = health.broken_links || [];
  const stalePages = health.stale_pages || [];
  const recommendations = health.recommendations || [];

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Documentation health centre</h1>
          <p className="muted">Reproducible score with explicit rules. Not-applicable metrics are excluded and their weight is redistributed.</p>
        </div>
        <div className="actions">
          <a className="btn btn-secondary" href={api.exportUrl(id, 'health', 'json')}>Export JSON</a>
          <a className="btn btn-secondary" href={api.exportUrl(id, 'health', 'md')}>Export Markdown</a>
        </div>
      </div>

      {error && <ErrorBox message={error} />}

      <div className="two-col">
        <section className="card health-summary">
          <span className="stat-label">Overall documentation health</span>
          <div className="health-score" data-testid="health-score">
            {health.score === null ? 'Not available' : `${health.score}`}
            {health.score !== null && <span className="health-max"> / 100</span>}
          </div>
          <div className="muted">{health.grade}</div>
          <p className="small muted">
            Applicable metric weight: {health.coverage}% of the total configured weight. Effective weights are shown in the table.
          </p>
        </section>
        <section className="card">
          <h2>Score breakdown</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>Base weight</th>
                  <th>Effective weight</th>
                  <th>Status</th>
                  <th>Score</th>
                </tr>
              </thead>
              <tbody>
                {health.metrics.map((m) => (
                  <tr key={m.id}>
                    <td>
                      {m.name}
                      <div className="small muted">{m.detail}</div>
                    </td>
                    <td>{Math.round(m.weight * 100)}%</td>
                    <td>{m.status === 'measured' ? `${(m.effective_weight * 100).toFixed(1)}%` : 'not applied'}</td>
                    <td>{m.status === 'measured' ? 'measured' : 'not applicable'}</td>
                    <td>{m.score === null ? '—' : `${m.score} / 100`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section className="card">
        <h2>Recommendations ({recommendations.length})</h2>
        {recommendations.length === 0 ? (
          <p className="muted">No recommendations. Every measured documentation check passed.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Metric</th><th>Recommendation</th><th>Source location</th></tr>
              </thead>
              <tbody>
                {recommendations.slice(0, 200).map((r, i) => (
                  <tr key={i}>
                    <td className="small">{r.metric}</td>
                    <td>{r.message}</td>
                    <td className="mono small">{r.file ? `${r.file}${r.line ? `:${r.line}` : ''}` : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="three-col">
        <section className="card">
          <h2>Missing documentation ({missingDocs.length})</h2>
          {missingDocs.length === 0 ? <p className="muted small">Nothing missing in the measured checks.</p> : (
            <ul className="list small">
              {missingDocs.slice(0, 50).map((item, i) => (
                <li key={i}>{item.message}{item.file ? ` (${item.file}${item.line ? `:${item.line}` : ''})` : ''}</li>
              ))}
            </ul>
          )}
        </section>
        <section className="card">
          <h2>Broken links ({brokenLinks.length})</h2>
          {brokenLinks.length === 0 ? <p className="muted small">No broken internal links were found in generated pages.</p> : (
            <ul className="list small">
              {brokenLinks.slice(0, 50).map((item, i) => <li key={i}>{item.message}</li>)}
            </ul>
          )}
        </section>
        <section className="card">
          <h2>Stale pages ({stalePages.length})</h2>
          {stalePages.length === 0 ? <p className="muted small">All generated pages match the current sources.</p> : (
            <ul className="list small">
              {stalePages.map((p) => <li key={p}>{p}</li>)}
            </ul>
          )}
        </section>
      </div>

      <section className="card">
        <h2>Method and limitations</h2>
        <p className="muted">{health.methodology}</p>
        <p className="small muted">{health.disclaimer}</p>
        <ul className="list small muted">
          <li>External link checking is disabled. Only internal links in generated pages are checked.</li>
          <li>Documentation coverage counts source-authored docstrings only. Generated summaries do not count as source documentation.</li>
          <li>Parameter and return checks work only when the source contains docstring parameter or return sections.</li>
          <li>Configuration checks cover environment variable reads found statically.</li>
        </ul>
      </section>
    </div>
  );
}
