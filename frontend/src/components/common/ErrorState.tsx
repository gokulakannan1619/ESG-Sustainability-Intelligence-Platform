import { AlertOctagon, RefreshCw } from 'lucide-react';
import { Button } from './Button';

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = 'Unable to load data',
  message,
  onRetry,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center rounded-card border border-red-200 bg-danger-light/40 px-6 py-10 text-center"
    >
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-danger-light text-danger">
        <AlertOctagon className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-text-main">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-text-secondary">{message}</p>
      {onRetry ? (
        <div className="mt-4">
          <Button
            variant="outline"
            size="sm"
            onClick={onRetry}
            icon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Retry
          </Button>
        </div>
      ) : null}
    </div>
  );
}
