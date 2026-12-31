import { useEffect, useState } from 'react';
import { api, ApiError, type Meta } from '../lib/api';
import { DEFAULT_GENERATION, loadGenerationDefaults, saveGenerationDefaults, type GenerationDefaults } from '../lib/settings';
import { useTheme } from '../lib/theme';
import GenerationSettings from '../components/GenerationSettings';
import { ErrorBox, KeyValue, Loading } from '../components/ui';

export default function SettingsHelp() {
  const { theme, setTheme } = useTheme();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [defaults, setDefaults] = useState<GenerationDefaults>(loadGenerationDefaults);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.meta().then(setMeta).catch((err) => setError(err instanceof ApiError ? err.message : 'Could not load application information.'));
  }, []);

  const save = () => {
    saveGenerationDefaults(defaults);
    setSaved(true);
    window.setTimeout(() => setSaved(false), 2500);
  };

  const reset = () => {
    setDefaults({ ...DEFAULT_GENERATION });
    saveGenerationDefaults({ ...DEFAULT_GENERATION });
    setSaved(true);
    window.setTimeout(() => setSaved(false), 2500);
  };

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Settings &amp; Help</h1>
          <p className="muted">Appearance, generation defaults, optional AI, supported languages, privacy and limitations.</p>
        </div>
      </div>

      {error && <ErrorBox message={error} />}

      <div className="two-col">
        <section className="card">
          <h2>Appearance</h2>
          <div className="form-row">
            <label htmlFor="app-theme">
              Application theme
              <select id="app-theme" value={theme} onChange={(e) => setTheme(e.target.value as 'light' | 'dark')}>
                <option value="dark">Dark</option>
                <option value="light">Light</option>
              </select>
            </label>
          </div>
          <p className="small muted">The theme is saved in this browser. The documentation website theme is set separately below.</p>
        </section>
        <section className="card">
          <h2>About this deployment</h2>
          {meta ? (
            <>
              <KeyValue label="Product">{meta.product} {meta.version}</KeyValue>
              <KeyValue label="Mode">{meta.mode === 'demo' ? 'Public demo (ephemeral session mode)' : 'Local mode'}</KeyValue>
              <KeyValue label="ZIP upload">{meta.limits.zip_upload ? 'enabled' : 'disabled in demo mode'}</KeyValue>
              <KeyValue label="Repository limits">max {meta.limits.max_files} files, {meta.limits.max_file_kb} KB per file, {meta.limits.analysis_seconds} s analysis budget</KeyValue>
              <KeyValue label="AI assistance">{meta.ai.enabled ? `${meta.ai.provider} (${meta.ai.model})` : 'disabled'}</KeyValue>
            </>
          ) : (
            <Loading label="Loading deployment information..." />
          )}
        </section>
      </div>

      <section className="card">
        <h2>Generation defaults</h2>
        <p className="muted small">These defaults are stored in this browser and used for new imports. Per-project settings can be changed on import.</p>
        <GenerationSettings value={defaults} onChange={setDefaults} meta={meta} idPrefix="defaults" />
        <div className="actions">
          <button type="button" className="btn btn-primary" onClick={save}>Save defaults</button>
          <button type="button" className="btn btn-secondary" onClick={reset}>Reset to defaults</button>
          {saved && <span className="badge ok" role="status">Saved</span>}
        </div>
      </section>

      <section className="card">
        <h2>Optional AI configuration</h2>
        <p className="muted">{meta?.ai?.note || 'AI assistance is optional and disabled by default.'}</p>
        <p className="small muted">
          AI never runs unless the server enables it, the project requests it and you give explicit consent.
          Only local Ollama endpoints are supported. The public demo never allows AI.
          To enable locally, set <code>AUTODOC_AI_ENABLED=true</code>, <code>AUTODOC_AI_CONSENT=true</code>, <code>AUTODOC_AI_ENDPOINT=http://127.0.0.1:11434</code> and <code>AUTODOC_AI_MODEL</code>.
          If the provider fails, deterministic generation is used.
        </p>
      </section>

      <section className="card">
        <h2>Supported languages</h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Language</th><th>Support</th><th>Parser</th></tr></thead>
            <tbody>
              {(meta?.supported_languages || []).map((l) => (
                <tr key={l.language}>
                  <td>{l.language}</td>
                  <td>{l.support}</td>
                  <td>{l.parser}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="two-col">
        <section className="card">
          <h2>Security and privacy</h2>
          <p className="muted">{meta?.privacy}</p>
          <ul className="list small muted">
            <li>Imported code is never executed. Archives are checked for path traversal, absolute paths, symlinks and size limits.</li>
            <li>Only public GitHub URLs on github.com over HTTPS are imported.</li>
            <li>Sensitive files such as .env and private keys are excluded and secret-like values are redacted.</li>
            <li>Projects are isolated per browser session. Other sessions cannot read your projects.</li>
            <li>Generated Markdown is treated as untrusted content. Raw HTML is not rendered.</li>
          </ul>
        </section>
        <section className="card">
          <h2>Known limitations</h2>
          <ul className="list small muted">
            <li>Static analysis does not observe runtime behavior. Dynamic imports, reflection and generated code may be missed.</li>
            <li>JavaScript, TypeScript and Java use pattern-based analyzers and may give partial results for complex syntax.</li>
            <li>API routes are detected for common FastAPI, Flask, Express and Spring patterns only.</li>
            <li>Documentation health measures documentation completeness only, not code quality, correctness or security.</li>
            <li>External link checking is disabled.</li>
            <li>Public demo mode stores projects for a limited time and may sleep when idle (cold starts).</li>
            <li>Generated summaries are deterministic descriptions of extracted facts. They can be incomplete.</li>
          </ul>
        </section>
      </div>
    </div>
  );
}
