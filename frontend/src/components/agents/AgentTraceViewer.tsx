import { RotateCcw } from 'lucide-react';
import { Button, Card, CardBody, CardHeader } from '@/components/common';
import type { WorkflowRun } from '@/types/esg';
import { AgentExecutionTimeline } from './AgentExecutionTimeline';
import { AgentStatusBadge } from './AgentStatusBadge';

interface AgentTraceViewerProps {
  workflow: WorkflowRun;
  onResume: (workflowId: string) => void;
}

export function AgentTraceViewer({ workflow, onResume }: AgentTraceViewerProps) {
  return (
    <Card>
      <CardHeader
        title={`Workflow ${workflow.id} · ${workflow.company_name}`}
        subtitle={workflow.objective}
        action={
          <div className="flex items-center gap-2">
            <AgentStatusBadge status={workflow.status} />
            {workflow.can_resume ? (
              <Button
                size="sm"
                variant="primary"
                icon={<RotateCcw className="h-3.5 w-3.5" />}
                onClick={() => onResume(workflow.id)}
              >
                Resume Checkpoint
              </Button>
            ) : null}
          </div>
        }
      />
      <CardBody className="space-y-4">
        <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-5">
          <div>
            <span className="text-text-secondary">Duration:</span>{' '}
            <strong>{workflow.duration_ms != null ? `${workflow.duration_ms} ms` : '—'}</strong>
          </div>
          <div>
            <span className="text-text-secondary">Tokens:</span>{' '}
            <strong>{workflow.token_usage ?? '—'}</strong>
          </div>
          <div>
            <span className="text-text-secondary">Tool Calls:</span>{' '}
            <strong>{workflow.tool_calls}</strong>
          </div>
          <div>
            <span className="text-text-secondary">Retries:</span>{' '}
            <strong>{workflow.retry_count}</strong>
          </div>
          <div>
            <span className="text-text-secondary">Cost:</span>{' '}
            <strong>
              {workflow.measurable_cost_usd != null
                ? `$${workflow.measurable_cost_usd.toFixed(4)}`
                : 'Not measured'}
            </strong>
          </div>
        </div>

        {workflow.error_message ? (
          <div className="rounded-lg border border-red-200 bg-danger-light/40 p-2.5 text-xs text-danger">
            {workflow.error_message}
          </div>
        ) : null}

        <div className="border-t border-border pt-3">
          <p className="mb-2 text-xs font-semibold text-text-main">Checkpoint Timeline</p>
          <AgentExecutionTimeline checkpoints={workflow.checkpoints} />
        </div>
      </CardBody>
    </Card>
  );
}
