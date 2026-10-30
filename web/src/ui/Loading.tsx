import { copy } from "@/lib/copy";

export function Loading({ label }: { label?: string }) {
  return (
    <div className="center" role="status" aria-live="polite">
      <span className="spin" />
      <span className="muted" style={{ marginLeft: 10 }}>
        {label ?? copy.status.loading}
      </span>
    </div>
  );
}

export function Failed({ onRetry }: { onRetry?: () => void }) {
  return (
    <div className="panel center" style={{ minHeight: 180 }}>
      <p>{copy.status.failed}</p>
      {onRetry ? (
        <button type="button" className="btn" onClick={onRetry}>
          {copy.status.retry}
        </button>
      ) : null}
    </div>
  );
}
