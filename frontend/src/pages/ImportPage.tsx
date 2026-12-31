import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api, ApiError, type Meta, type SampleInfo } from '../lib/api';
import { loadGenerationDefaults, saveGenerationDefaults, toApiSettings, type GenerationDefaults } from '../lib/settings';
import GenerationSettings from '../components/GenerationSettings';
import { ErrorBox } from '../components/ui';

type Tab = 'github' | 'zip' | 'sample';

const GITHUB_RE = /^https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\/?$/;

export default function ImportPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const initialTab = (params.get('tab') as Tab) || 'github';
  const [tab, setTab] = useState<Tab>(['github', 'zip', 'sample'].includes(initialTab) ? initialTab : 'github');
  const [meta, setMeta] = useState<Meta | null>(null);
  const [samples, setSamples] = useState<SampleInfo[]>([]);
  const [settings, setSettings] = useState<GenerationDefaults>(loadGenerationDefaults);
  const [url, setUrl] = useState('');
  const [ref, setRef] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [urlError, setUrlError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.meta().then(setMeta).catch(() => setMeta(null));
    api.samples().then(setSamples).catch(() => setSamples([]));
  }, []);

  const start = async (action: () => Promise<{ project_id: string }>) => {
    setBusy(true);
    setError(null);
    try {
      saveGenerationDefaults(settings);
      const res = await action();
      navigate(`/projects/${res.project_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'The import could not be started.');
    } finally {
      setBusy(false);
    }
  };

  const submitGithub = () => {
    const value = url.trim();
    if (!value) {
      setUrlError('Enter a public GitHub repository URL.');
      return;
    }
    if (!GITHUB_RE.test(value)) {
      setUrlError('Use the form https://github.com/owner/repo. Only public GitHub repositories are supported.');
      return;
    }
    if (ref && !/^[A-Za-z0-9._/-]{1,100}$/.test(ref.trim())) {
      setUrlError('The branch or commit reference contains unsupported characters.');
      return;
    }
    setUrlError(null);
    void start(() => api.importGithub(value, ref.trim() || undefined, toApiSettings(settings)));
  };

  const submitZip = () => {
    if (!file) {
      setError('Choose a .zip archive first.');
      return;
    }
    if (!file.name.toLowerCase().endsWith('.zip')) {
      setError('Only .zip archives are accepted.');
      return;
    }
    if (meta && file.size > meta.limits.max_zip_mb * 1024 * 1024) {
      setError(`The archive is larger than the ${meta.limits.max_zip_mb} MB limit.`);
      return;
    }
    void start(() => api.importZip(file, toApiSettings(settings)));
  };

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Import repository</h1>
          <p className="muted">Analyze a public GitHub repository, upload a ZIP archive or choose a bundled sample project.</p>
        </div>
      </div>

      <div className="tabs" role="tablist" aria-label="Import method">
        <button type="button" role="tab" aria-selected={tab === 'github'} className={tab === 'github' ? 'tab active' : 'tab'} onClick={() => setTab('github')}>
          Public GitHub URL
        </button>
        <button type="button" role="tab" aria-selected={tab === 'zip'} className={tab === 'zip' ? 'tab active' : 'tab'} onClick={() => setTab('zip')}>
          ZIP archive
        </button>
        <button type="button" role="tab" aria-selected={tab === 'sample'} className={tab === 'sample' ? 'tab active' : 'tab'} onClick={() => setTab('sample')}>
          Sample projects
        </button>
      </div>

      {error && <ErrorBox message={error} />}

      {tab === 'github' && (
        <section className="card" role="tabpanel">
          <h2>Public GitHub repository</h2>
          <p className="muted small">Only public repositories on github.com over HTTPS are accepted. Git submodules, hooks and build scripts are never run.</p>
          <div className="form-row">
            <label htmlFor="gh-url" className="span-2">
              Repository URL
              <input id="gh-url" type="text" placeholder="https://github.com/owner/repo" value={url} onChange={(e) => setUrl(e.target.value)} />
            </label>
            <label htmlFor="gh-ref" className="span-2">
              Branch or commit (optional)
              <input id="gh-ref" type="text" placeholder="main" value={ref} onChange={(e) => setRef(e.target.value)} />
            </label>
          </div>
          {urlError && <div className="error-box" role="alert">{urlError}</div>}
          <GenerationSettings value={settings} onChange={setSettings} meta={meta} idPrefix="gh" />
          <div className="actions">
            <button type="button" className="btn btn-primary" onClick={submitGithub} disabled={busy}>
              {busy ? 'Starting analysis...' : 'Analyze repository'}
            </button>
          </div>
        </section>
      )}

      {tab === 'zip' && (
        <section className="card" role="tabpanel">
          <h2>Upload ZIP archive</h2>
          {meta && !meta.limits.zip_upload ? (
            <div className="error-box" role="alert">
              ZIP upload is disabled in public demo mode to protect shared resources. Use a bundled sample project or a public GitHub repository. ZIP upload is available in local mode.
            </div>
          ) : (
            <>
              <p className="muted small">
                Limits: {meta?.limits.max_zip_mb ?? 25} MB compressed, {meta?.limits.max_uncompressed_mb ?? 100} MB uncompressed, {meta?.limits.max_zip_files ?? 1500} files.
                Unsafe archives (path traversal, absolute paths, symlinks, encrypted entries) are rejected. Sensitive files such as .env and private keys are excluded.
              </p>
              <label htmlFor="zip-file">
                Archive
                <input id="zip-file" type="file" accept=".zip,application/zip" onChange={(e) => setFile(e.target.files?.[0] || null)} />
              </label>
              {file && <p className="small muted">Selected: {file.name} ({(file.size / 1024).toFixed(1)} KB)</p>}
            </>
          )}
          <GenerationSettings value={settings} onChange={setSettings} meta={meta} idPrefix="zip" />
          <div className="actions">
            <button type="button" className="btn btn-primary" onClick={submitZip} disabled={busy || (meta ? !meta.limits.zip_upload : false)}>
              {busy ? 'Uploading...' : 'Upload and analyze'}
            </button>
          </div>
        </section>
      )}

      {tab === 'sample' && (
        <section className="card" role="tabpanel">
          <h2>Bundled sample projects</h2>
          <p className="muted small">Sample projects are labelled and bundled with the application. They show real analysis and generation.</p>
          <div className="sample-grid">
            {samples.map((s) => (
              <article key={s.id} className="sample-card">
                <div className="row-between">
                  <h3>{s.name}</h3>
                  <span className="badge accent">sample</span>
                </div>
                <p className="muted small">{s.description}</p>
                <p className="small">Languages: {s.languages.join(', ')}</p>
                <button type="button" className="btn btn-primary btn-small" disabled={busy} onClick={() => void start(() => api.importSample(s.id, toApiSettings(settings)))}>
                  Analyze sample
                </button>
              </article>
            ))}
          </div>
          <GenerationSettings value={settings} onChange={setSettings} meta={meta} idPrefix="sample" />
        </section>
      )}
    </div>
  );
}
