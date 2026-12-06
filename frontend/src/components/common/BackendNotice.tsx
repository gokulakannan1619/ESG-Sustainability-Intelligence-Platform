import { AlertTriangle, RefreshCw, ServerOff } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button } from './Button';
import { env } from '@/config/env';

interface BackendNoticeProps {
  message?: string;
  onRetry?: () => void;
  backendConnected?: boolean;
  signInHref?: string;
}

export function BackendNotice({
  message = `Unable to load live data from the Flask API at ${env.apiBaseUrl}. Check the backend connection and authentication.`,
  onRetry,
  backendConnected = false,
  signInHref,
}: BackendNoticeProps) {
  const Icon = backendConnected ? AlertTriangle : ServerOff;

  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-amber-200 bg-warning-light/50 px-4 py-3 text-xs text-amber-950"
    >
      <div className="flex items-center gap-2.5">
        <Icon className="h-4 w-4 shrink-0 text-warning" />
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
      {signInHref ? (
        <Link
          to={signInHref}
          className="inline-flex h-8 items-center rounded-lg border border-border bg-card px-3 text-xs font-medium text-text-main hover:bg-workspace"
        >
          Sign in
        </Link>
      ) : null}
    </div>
  );
}
