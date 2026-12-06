import { CheckCircle2, Clock, XCircle } from 'lucide-react';
import type { WorkflowCheckpoint } from '@/types/esg';

interface AgentExecutionTimelineProps {
  checkpoints: WorkflowCheckpoint[];
}

export function AgentExecutionTimeline({ checkpoints }: AgentExecutionTimelineProps) {
  if (checkpoints.length === 0) {
    return (
      <p className="text-xs text-text-secondary">
        No checkpoints recorded for this workflow run yet.
      </p>
    );
  }

  return (
    <ol className="space-y-2.5">
      {checkpoints.map((cp) => (
        <li key={cp.id} className="flex items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            {cp.status === 'completed' ? (
              <CheckCircle2 className="h-4 w-4 text-success shrink-0" />
            ) : cp.status === 'failed' ? (
              <XCircle className="h-4 w-4 text-danger shrink-0" />
            ) : (
              <Clock className="h-4 w-4 text-text-secondary shrink-0" />
            )}
            <span className="font-medium text-text-main">{cp.step_name}</span>
          </div>
          <span className="text-right text-text-secondary">
            {cp.duration_ms != null ? `${cp.duration_ms} ms · ` : ''}
            {cp.tokens_used != null ? `${cp.tokens_used} tokens · ` : ''}
            {cp.retry_number ? `${cp.retry_number} retries · ` : ''}
            {cp.created_at}
          </span>
        </li>
      ))}
    </ol>
  );
}
