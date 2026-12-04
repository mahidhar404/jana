import { copy } from "@/lib/copy";

/** A load that failed, with the retry next to the message. */
export function LoadFailed({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="panel center" style={{ minHeight: 160 }}>
      <p role="alert">{copy.status.failed}</p>
      <button type="button" className="btn" onClick={onRetry}>{copy.status.retry}</button>
    </div>
  );
}
