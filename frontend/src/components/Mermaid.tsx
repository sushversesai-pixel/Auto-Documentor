import { useEffect, useId, useRef, useState } from 'react';
import { useTheme } from '../lib/theme';

interface Props {
  code: string;
  caption?: string;
}

/** Render Mermaid source with the strict security level. Falls back to the source text on error. */
export default function Mermaid({ code, caption }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  const reactId = useId();
  const { theme } = useTheme();

  useEffect(() => {
    let cancelled = false;
    setError(null);
    const render = async () => {
      try {
        const mermaid = (await import('mermaid')).default;
        mermaid.initialize({
          startOnLoad: false,
          securityLevel: 'strict',
          theme: theme === 'dark' ? 'dark' : 'default',
          fontFamily: 'inherit',
        });
        const id = `mermaid-${reactId.replace(/[^a-zA-Z0-9]/g, '')}-${Date.now()}`;
        const result = await mermaid.render(id, code);
        if (!cancelled && containerRef.current) {
          containerRef.current.innerHTML = result.svg;
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Diagram could not be rendered.');
        }
      }
    };
    void render();
    return () => {
      cancelled = true;
    };
  }, [code, theme, reactId]);

  return (
    <figure className="diagram">
      {error ? (
        <div className="diagram-error">
          <p className="muted">The diagram could not be rendered. Mermaid source:</p>
          <pre>{code}</pre>
        </div>
      ) : (
        <div ref={containerRef} className="diagram-canvas" data-testid="mermaid-canvas" />
      )}
      {caption && <figcaption className="muted small">{caption}</figcaption>}
    </figure>
  );
}
