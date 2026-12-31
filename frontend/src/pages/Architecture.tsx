import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { api, ApiError } from '../lib/api';
import Mermaid from '../components/Mermaid';
import { EmptyState, ErrorBox, Loading } from '../components/ui';

const LABELS: Record<string, string> = {
  'architecture-overview': 'High-level architecture',
  'module-dependencies': 'Module dependencies',
  packages: 'Package relationships',
  'class-inheritance': 'Class inheritance',
  'api-routes': 'API route map',
};

export default function Architecture() {
  const { id = '' } = useParams();
  const [diagrams, setDiagrams] = useState<Record<string, string>>({});
  const [available, setAvailable] = useState<string[]>([]);
  const [selected, setSelected] = useState<string>('');
  const [showSource, setShowSource] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.architecture(id)
      .then((data) => {
        setDiagrams(data.diagrams);
        setAvailable(data.available);
        setSelected(data.available[0] || '');
        setError(null);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Could not load architecture diagrams.'))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <Loading label="Loading diagrams..." />;
  if (error) return <ErrorBox message={error} />;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Architecture explorer</h1>
          <p className="muted">Diagrams are built from relationships extracted by static analysis. They do not show runtime communication.</p>
        </div>
      </div>

      {available.length === 0 ? (
        <EmptyState title="No architecture diagrams">
          No module imports, class inheritance or API routes were found to draw. Check the analysis warnings on the project overview.
        </EmptyState>
      ) : (
        <>
          <section className="card">
            <div className="diagram-toolbar">
              <label htmlFor="diagram-select">
                Diagram
                <select id="diagram-select" value={selected} onChange={(e) => setSelected(e.target.value)}>
                  {available.map((name) => (
                    <option key={name} value={name}>{LABELS[name] || name}</option>
                  ))}
                </select>
              </label>
              <div className="actions">
                <label className="checkbox small">
                  <input type="checkbox" checked={showSource} onChange={(e) => setShowSource(e.target.checked)} />
                  Show Mermaid source
                </label>
                <a className="btn btn-secondary btn-small" href={api.diagramUrl(id, selected)}>Export .mmd</a>
              </div>
            </div>
            <div className="diagram-tabs">
              {available.map((name) => (
                <button key={name} type="button" className={name === selected ? 'tab active' : 'tab'} onClick={() => setSelected(name)}>
                  {LABELS[name] || name}
                </button>
              ))}
            </div>
            {selected && diagrams[selected] && (
              <>
                <Mermaid code={diagrams[selected]} caption="Solid arrows: relationships found in source. Dashed arrows or 'external' labels: inferred from imports, outside analyzed files." />
                {showSource && (
                  <pre className="code-block" aria-label="Mermaid source">{diagrams[selected]}</pre>
                )}
              </>
            )}
            <p className="small muted">
              Large repositories are grouped by directory or limited to {25} nodes by default to keep diagrams readable. Change the limit in generation settings.
            </p>
          </section>

          <section className="card">
            <h2>Diagram filtering</h2>
            <p className="muted small">
              The module dependency and class inheritance diagrams can be regenerated with a different node limit from the project overview or import settings.
              Available diagrams for this project: {available.map((n) => LABELS[n] || n).join(', ')}.
            </p>
          </section>
        </>
      )}
    </div>
  );
}
