import { Link, NavLink, Outlet, useLocation, useParams } from 'react-router-dom';
import { useTheme } from '../lib/theme';

const DOCS_URL = 'https://sushversesai-pixel.github.io/Auto-Documentor/';
const REPO_URL = 'https://github.com/sushversesai-pixel/Auto-Documentor';

const PROJECT_TABS = [
  { to: '', label: 'Overview', end: true },
  { to: 'docs', label: 'Documentation' },
  { to: 'architecture', label: 'Architecture' },
  { to: 'health', label: 'Health' },
];

function Breadcrumbs() {
  const location = useLocation();
  const params = useParams();
  const parts = location.pathname.split('/').filter(Boolean);
  return (
    <nav className="breadcrumbs" aria-label="Breadcrumb">
      <Link to="/dashboard">Dashboard</Link>
      {parts[0] === 'projects' && params.id && (
        <>
          <span aria-hidden="true">/</span>
          <Link to={`/projects/${params.id}`}>Project</Link>
        </>
      )}
      {parts[2] && (
        <>
          <span aria-hidden="true">/</span>
          <span>{parts[2] === 'docs' ? 'Documentation' : parts[2] === 'architecture' ? 'Architecture' : 'Health'}</span>
        </>
      )}
      {parts[0] === 'import' && (
        <>
          <span aria-hidden="true">/</span>
          <span>Import</span>
        </>
      )}
      {parts[0] === 'settings' && (
        <>
          <span aria-hidden="true">/</span>
          <span>Settings &amp; Help</span>
        </>
      )}
    </nav>
  );
}

export default function Layout() {
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const params = useParams();
  const inProject = location.pathname.startsWith('/projects/') && params.id;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link to="/" className="brand" aria-label="Auto Documenter home">
          <span className="brand-mark" aria-hidden="true">AD</span>
          <span>
            Auto<span className="brand-muted">Documenter</span>
          </span>
        </Link>
        <nav className="side-nav" aria-label="Main navigation">
          <NavLink to="/dashboard" end>Dashboard</NavLink>
          <NavLink to="/import">Import repository</NavLink>
          <NavLink to="/settings">Settings &amp; Help</NavLink>
        </nav>
        <div className="sidebar-footer">
          <a href={DOCS_URL} target="_blank" rel="noopener noreferrer">Product documentation</a>
          <a href={REPO_URL} target="_blank" rel="noopener noreferrer">GitHub repository</a>
        </div>
      </aside>
      <div className="content-shell">
        <header className="topbar">
          <Breadcrumbs />
          <button type="button" className="btn btn-ghost" onClick={toggleTheme} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}>
            {theme === 'dark' ? 'Light mode' : 'Dark mode'}
          </button>
        </header>
        {inProject && (
          <nav className="project-tabs" aria-label="Project sections">
            {PROJECT_TABS.map((tab) => (
              <NavLink key={tab.label} to={`/projects/${params.id}${tab.to ? `/${tab.to}` : ''}`} end={tab.end}>
                {tab.label}
              </NavLink>
            ))}
          </nav>
        )}
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
