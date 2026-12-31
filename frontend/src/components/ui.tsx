import type { ReactNode } from 'react';
import type { Health } from '../lib/api';

export function Loading({ label = 'Loading...' }: { label?: string }) {
  return (
    <div className="state-box" role="status">
      {label}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="error-box" role="alert">
      <span>{message}</span>
      {onRetry && (
        <button type="button" className="btn btn-small" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="state-box empty">
      <strong>{title}</strong>
      {children && <div className="muted">{children}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const cls =
    status === 'completed' ? 'badge ok' : status === 'failed' ? 'badge danger' : status === 'analyzing' || status === 'running' || status === 'pending' ? 'badge warn' : 'badge';
  return <span className={cls}>{status}</span>;
}

export function ProgressBar({ value, label }: { value: number; label?: string }) {
  return (
    <div className="progress-wrap">
      {label && <div className="small muted">{label}</div>}
      <div className="progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={value}>
        <div className="progress-fill" style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
      </div>
    </div>
  );
}

export function ScorePill({ health }: { health?: Health | { score: number | null; grade?: string } }) {
  if (!health || health.score === null || health.score === undefined) {
    return <span className="badge">not available</span>;
  }
  const cls = health.score >= 85 ? 'badge ok' : health.score >= 70 ? 'badge accent' : health.score >= 50 ? 'badge warn' : 'badge danger';
  return <span className={cls}>{health.score} / 100</span>;
}

export function KeyValue({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="kv">
      <span className="kv-label">{label}</span>
      <span className="kv-value">{children}</span>
    </div>
  );
}
