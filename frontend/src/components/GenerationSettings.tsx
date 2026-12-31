import type { Meta } from '../lib/api';
import type { GenerationDefaults } from '../lib/settings';

interface Props {
  value: GenerationDefaults;
  onChange: (next: GenerationDefaults) => void;
  meta?: Meta | null;
  idPrefix?: string;
  showOverwrite?: boolean;
}

const ACCENTS = ['teal', 'blue', 'indigo', 'green', 'purple', 'orange'];

export default function GenerationSettings({ value, onChange, meta, idPrefix = 'gen', showOverwrite = true }: Props) {
  const aiEnabled = Boolean(meta?.ai?.enabled);
  const update = (patch: Partial<GenerationDefaults>) => onChange({ ...value, ...patch });

  const setExcludes = (text: string) =>
    update({
      excludes: text
        .split(/[\n,]/)
        .map((s) => s.trim().replace(/^[/\\]+|[/\\]+$/g, ''))
        .filter(Boolean),
    });

  return (
    <div className="settings-grid">
      <label htmlFor={`${idPrefix}-theme`}>
        Documentation site theme
        <select id={`${idPrefix}-theme`} value={value.theme} onChange={(e) => update({ theme: e.target.value as 'light' | 'dark' })}>
          <option value="light">Light (with dark toggle)</option>
          <option value="dark">Dark (default)</option>
        </select>
      </label>
      <label htmlFor={`${idPrefix}-accent`}>
        Branding accent colour
        <select id={`${idPrefix}-accent`} value={value.accent} onChange={(e) => update({ accent: e.target.value })}>
          {ACCENTS.map((a) => (
            <option key={a} value={a}>
              {a}
            </option>
          ))}
        </select>
      </label>
      <label htmlFor={`${idPrefix}-nodes`}>
        Diagram node limit (5-60)
        <input
          id={`${idPrefix}-nodes`}
          type="number"
          min={5}
          max={60}
          value={value.max_diagram_nodes}
          onChange={(e) => update({ max_diagram_nodes: Math.max(5, Math.min(60, Number(e.target.value) || 25)) })}
        />
      </label>
      <label htmlFor={`${idPrefix}-excludes`} className="span-2">
        Excluded paths or folders (comma or newline separated)
        <textarea
          id={`${idPrefix}-excludes`}
          rows={2}
          placeholder="docs, migrations, vendor"
          value={value.excludes.join(', ')}
          onChange={(e) => setExcludes(e.target.value)}
        />
      </label>
      <label className="checkbox">
        <input id={`${idPrefix}-build`} type="checkbox" checked={value.build_site} onChange={(e) => update({ build_site: e.target.checked })} />
        Build the MkDocs website after generation
      </label>
      {showOverwrite && (
        <label className="checkbox">
          <input id={`${idPrefix}-overwrite`} type="checkbox" checked={value.overwrite} onChange={(e) => update({ overwrite: e.target.checked })} />
          Overwrite pages that were edited by hand
        </label>
      )}
      <label className="checkbox">
        <input
          id={`${idPrefix}-ai`}
          type="checkbox"
          checked={value.use_ai && aiEnabled}
          disabled={!aiEnabled}
          onChange={(e) => update({ use_ai: e.target.checked, ai_consent: e.target.checked ? value.ai_consent : false })}
        />
        Use optional AI assistance for symbol explanations {aiEnabled ? '' : '(disabled on this server)'}
      </label>
      {aiEnabled && value.use_ai && (
        <label className="checkbox span-2">
          <input
            id={`${idPrefix}-ai-consent`}
            type="checkbox"
            checked={value.ai_consent}
            onChange={(e) => update({ ai_consent: e.target.checked })}
          />
          I consent to send short redacted source excerpts (signatures and docstrings) to the configured local AI provider.
          AI output is labelled as AI-generated and unverified.
        </label>
      )}
    </div>
  );
}
