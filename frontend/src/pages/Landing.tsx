import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, ApiError } from '../lib/api';
import { toApiSettings, loadGenerationDefaults } from '../lib/settings';
import { useTheme } from '../lib/theme';
import { ErrorBox } from '../components/ui';

const DOCS_URL = 'https://sushversesai-pixel.github.io/Auto-Documentor/';
const REPO_URL = 'https://github.com/sushversesai-pixel/Auto-Documenter';

const FEATURES = [
  {
    title: 'Static source analysis',
    text: 'Python AST analysis, plus static analysis for JavaScript, TypeScript and Java. Extracts classes, functions, methods, parameters, docstrings, imports, routes and dependencies.',
  },
  {
    title: 'Documentation generation',
    text: 'Deterministic Markdown pages: overview, getting started, modules, classes, functions, API routes, dependencies, configuration, testing and limitations. No API key needed.',
  },
  {
    title: 'Architecture diagrams',
    text: 'Mermaid diagrams built from real module imports, class inheritance and API routes. Labels are sanitized and large graphs are grouped.',
  },
  {
    title: 'Documentation health',
    text: 'A reproducible score with six weighted metrics, explicit not-applicable handling, source locations and actionable recommendations.',
  },
  {
    title: 'Incremental regeneration',
    text: 'File hashes and per-page source maps detect what changed. Only affected pages are regenerated. Manual edits are preserved.',
  },
  {
    title: 'MkDocs websites and exports',
    text: 'Builds a Material MkDocs site with search and dark mode. Export Markdown, MkDocs config, diagrams, health reports or the full site as ZIP.',
  },
];

export default function Landing() {
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const trySample = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.importSample('sample-python', toApiSettings(loadGenerationDefaults()));
      navigate(`/projects/${res.project_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not start the sample project.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="landing">
      <header className="landing-header">
        <Link to="/" className="brand" aria-label="Auto Documenter home">
          <span className="brand-mark" aria-hidden="true">AD</span>
          <span>Auto<span className="brand-muted">Documenter</span></span>
        </Link>
        <nav className="landing-nav" aria-label="Landing navigation">
          <a href={DOCS_URL} target="_blank" rel="noopener noreferrer">Documentation</a>
          <a href={REPO_URL} target="_blank" rel="noopener noreferrer">GitHub</a>
          <button type="button" className="btn btn-ghost" onClick={toggleTheme} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}>
            {theme === 'dark' ? 'Light' : 'Dark'}
          </button>
          <Link to="/dashboard" className="btn btn-secondary">Open dashboard</Link>
        </nav>
      </header>

      <section className="hero">
        <p className="eyebrow">Developer productivity tool</p>
        <h1>Auto Documenter</h1>
        <p className="tagline">From source code to living documentation.</p>
        <p className="hero-text">
          Codebases drift away from their documentation. Auto Documenter reads your repository, extracts real symbols,
          routes and dependencies, generates structured Markdown and MkDocs websites, finds documentation gaps and scores
          documentation health. The core engine works with no AI, no API key and no internet connection.
        </p>
        <div className="hero-actions">
          <Link to="/import" className="btn btn-primary">Analyze a repository</Link>
          <button type="button" className="btn btn-secondary" onClick={trySample} disabled={busy}>
            {busy ? 'Starting sample...' : 'Try a sample project'}
          </button>
          <Link to="/dashboard" className="btn btn-ghost">Dashboard</Link>
        </div>
        {error && <ErrorBox message={error} />}
      </section>

      <section className="feature-grid" aria-label="Features">
        {FEATURES.map((f) => (
          <article key={f.title} className="card">
            <h2>{f.title}</h2>
            <p>{f.text}</p>
          </article>
        ))}
      </section>

      <section className="card">
        <h2>How it works</h2>
        <ol className="steps">
          <li><strong>Import</strong> a public GitHub repository, a ZIP archive (local mode) or a bundled sample project.</li>
          <li><strong>Analyze</strong> source files with static analyzers. Secrets are detected and redacted. Imported code is never executed.</li>
          <li><strong>Generate</strong> documentation pages, Mermaid diagrams and a documentation health report from extracted facts.</li>
          <li><strong>Review and regenerate</strong> pages after code changes. Manual edits are kept unless you choose to overwrite them.</li>
          <li><strong>Export</strong> Markdown, MkDocs config, diagrams, the health report or a ZIP of the built website.</li>
        </ol>
      </section>

      <footer className="landing-footer">
        <span>Auto Documenter 2.0</span>
        <span className="footer-links">
          <a href={REPO_URL} target="_blank" rel="noopener noreferrer">GitHub repository</a>
          <a href={DOCS_URL} target="_blank" rel="noopener noreferrer">Documentation</a>
          <Link to="/settings">Limitations and privacy</Link>
        </span>
      </footer>
    </div>
  );
}
