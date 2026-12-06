import { RefreshCw, ServerOff } from 'lucide-react';
import { Button } from './Button';

interface BackendNoticeProps {
  message?: string;
  onRetry?: () => void;
}

export function BackendNotice({
  message = 'Flask backend (http://localhost:5000) is not running yet. Start the backend in Phase 5+ to load and persist live MySQL & ChromaDB records.',
  onRetry,
}: BackendNoticeProps) {
  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-amber-200 bg-warning-light/50 px-4 py-3 text-xs text-amber-950"
    >
      <div className="flex items-center gap-2.5">
        <ServerOff className="h-4 w-4 shrink-0 text-warning" />
        <span>{message}</span>
      </div>
      {onRetry ? (
        <Button
          size="sm"
          variant="outline"
          icon={<RefreshCw className="h-3.5 w-3.5" />}
          onClick={onRetry}
        >
          Retry Connection
        </Button>
      ) : null}
    </div>
  );
}
