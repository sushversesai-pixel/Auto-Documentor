import { useCallback, useEffect, useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';
import { api, ApiError, type PageContent, type PageInfo } from '../lib/api';
import Markdown from '../components/Markdown';
import { EmptyState, ErrorBox, Loading, ProgressBar } from '../components/ui';

export default function DocsWorkspace() {
  const { id = '' } = useParams();
  const [pages, setPages] = useState<PageInfo[]>([]);
  const [selected, setSelected] = useState<string>('');
  const [doc, setDoc] = useState<PageContent | null>(null);
  const [filter, setFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [docLoading, setDocLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState('');
  const [saving, setSaving] = useState(false);
  const [overwrite, setOverwrite] = useState(false);
  const [jobStatus, setJobStatus] = useState<{ status: string; progress: number; step: string; error: string | null } | null>(null);

  const loadPages = useCallback(async (preferred?: string) => {
    try {
      const data = await api.docs(id);
      setPages(data.pages);
      setSelected((current) => {
        if (preferred && data.pages.some((p) => p.path === preferred)) return preferred;
        if (current && data.pages.some((p) => p.path === current)) return current;
        if (data.pages.some((p) => p.path === 'index.md')) return 'index.md';
        return data.pages[0]?.path || '';
      });
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not load documentation pages.');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadPages();
  }, [loadPages]);

  useEffect(() => {
    if (!selected) {
      setDoc(null);
      return;
    }
    setDocLoading(true);
    setEditing(false);
    api.doc(id, selected)
      .then((data) => {
        setDoc(data);
        setDraft(data.content);
        setError(null);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Could not load the page.'))
      .finally(() => setDocLoading(false));
  }, [id, selected]);

  const filtered = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return pages;
    return pages.filter((p) => p.path.toLowerCase().includes(q) || p.title.toLowerCase().includes(q));
  }, [filter, pages]);

  const save = async () => {
    if (!doc) return;
    setSaving(true);
    setError(null);
    try {
      await api.saveDoc(id, doc.path, draft);
      const saved = await api.doc(id, doc.path);
      setDoc(saved);
      setEditing(false);
      setNotice('Page saved. It is marked as manually edited and will be kept on regeneration.');
      await loadPages(doc.path);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not save the page.');
    } finally {
      setSaving(false);
    }
  };

  const regenerate = async () => {
    setError(null);
    setNotice(null);
    try {
      const res = await api.regenerate(id, overwrite);
      setJobStatus({ status: res.job.status, progress: res.job.progress, step: res.job.step, error: null });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not start regeneration.');
    }
  };

  useEffect(() => {
    if (!jobStatus || !['pending', 'running'].includes(jobStatus.status)) return;
    const timer = window.setInterval(async () => {
      try {
        const job = await api.job(id);
        setJobStatus({ status: job.status, progress: job.progress, step: job.step, error: job.error });
        if (job.status === 'completed') {
          setNotice(`Documentation regenerated. ${job.result?.changes?.summary || ''}`.trim());
          await loadPages(selected);
          if (selected) {
            const fresh = await api.doc(id, selected);
            setDoc(fresh);
            setDraft(fresh.content);
          }
        }
      } catch {
        // Keep polling.
      }
    }, 1000);
    return () => window.clearInterval(timer);
  }, [jobStatus, id, loadPages, selected]);

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Documentation workspace</h1>
          <p className="muted">Preview generated pages, read source references and edit pages. Manual edits are kept on regeneration.</p>
        </div>
        <div className="actions">
          <label className="checkbox small">
            <input type="checkbox" checked={overwrite} onChange={(e) => setOverwrite(e.target.checked)} />
            Overwrite manual edits
          </label>
          <button type="button" className="btn btn-primary" onClick={() => void regenerate()} disabled={jobStatus?.status === 'running' || jobStatus?.status === 'pending'}>
            {jobStatus && ['pending', 'running'].includes(jobStatus.status) ? 'Regenerating...' : 'Regenerate'}
          </button>
        </div>
      </div>

      {error && <ErrorBox message={error} />}
      {notice && <div className="notice-box" role="status">{notice}</div>}
      {jobStatus && ['pending', 'running'].includes(jobStatus.status) && <ProgressBar value={jobStatus.progress} label={`${jobStatus.progress}% · ${jobStatus.step}`} />}
      {jobStatus?.status === 'failed' && <ErrorBox message={jobStatus.error || 'Regeneration failed.'} />}

      {loading ? (
        <Loading label="Loading pages..." />
      ) : pages.length === 0 ? (
        <EmptyState title="No documentation pages yet">Wait for analysis to finish or return to the project overview.</EmptyState>
      ) : (
        <div className="docs-layout">
          <aside className="docs-nav card">
            <input
              type="search"
              placeholder="Search pages..."
              aria-label="Search documentation pages"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />
            <div className="page-list">
              {filtered.map((p) => (
                <button
                  key={p.path}
                  type="button"
                  className={p.path === selected ? 'page-item active' : 'page-item'}
                  onClick={() => setSelected(p.path)}
                >
                  <span className="page-title">{p.title}</span>
                  <span className="page-meta small muted">
                    {p.path}
                    {p.edited && <span className="badge warn tiny">edited</span>}
                  </span>
                </button>
              ))}
              {filtered.length === 0 && <p className="small muted">No pages match "{filter}".</p>}
            </div>
          </aside>

          <section className="docs-main card">
            {docLoading ? (
              <Loading label="Loading page..." />
            ) : doc ? (
              <>
                <div className="docs-toolbar">
                  <div>
                    <span className="mono small">{doc.path}</span>{' '}
                    {doc.edited ? <span className="badge warn">Edited manually</span> : <span className="badge accent">Generated</span>}
                  </div>
                  <div className="actions">
                    {!editing ? (
                      <button type="button" className="btn btn-secondary btn-small" onClick={() => { setDraft(doc.content); setEditing(true); setNotice(null); }}>
                        Edit
                      </button>
                    ) : (
                      <>
                        <button type="button" className="btn btn-primary btn-small" onClick={() => void save()} disabled={saving}>
                          {saving ? 'Saving...' : 'Save'}
                        </button>
                        <button type="button" className="btn btn-ghost btn-small" onClick={() => { setEditing(false); setDraft(doc.content); }}>
                          Cancel
                        </button>
                      </>
                    )}
                  </div>
                </div>
                {doc.sources && doc.sources.length > 0 && (
                  <div className="sources small muted">
                    Source references: {doc.sources.map((s) => (s === '*' ? 'whole repository' : s)).join(', ')}
                  </div>
                )}
                {editing ? (
                  <>
                    <textarea
                      className="editor"
                      aria-label="Edit page markdown"
                      value={draft}
                      onChange={(e) => setDraft(e.target.value)}
                      rows={24}
                    />
                    <p className="small muted">Markdown is saved as plain text. Raw HTML is not rendered in the preview.</p>
                  </>
                ) : (
                  <Markdown content={doc.content} />
                )}
              </>
            ) : (
              <EmptyState title="Select a page">Choose a page from the list to preview it.</EmptyState>
            )}
          </section>
        </div>
      )}

      <section className="card">
        <h2>Exports</h2>
        <div className="link-list horizontal">
          <a href={api.exportUrl(id, 'markdown')}>Markdown ZIP</a>
          <a href={api.exportUrl(id, 'all')}>Full documentation ZIP</a>
          <a href={api.exportUrl(id, 'mkdocs')}>MkDocs configuration</a>
          <a href={api.exportUrl(id, 'site')}>Built website ZIP</a>
          <a href={api.exportUrl(id, 'diagrams')}>Mermaid diagrams ZIP</a>
        </div>
      </section>
    </div>
  );
}
