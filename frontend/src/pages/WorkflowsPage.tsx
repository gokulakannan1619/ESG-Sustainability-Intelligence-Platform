import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity } from 'lucide-react';
import { AgentTraceViewer } from '@/components/agents';
import { BackendNotice, EmptyState, LoadingSkeleton } from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { aiOperationsService } from '@/services/esgServices';

export function WorkflowsPage() {
  const { selectedCompanyId } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['workflows', selectedCompanyId],
    queryFn: () => aiOperationsService.listWorkflows(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    refetchInterval: (query) =>
      query.state.data?.some((workflow) => workflow.status === 'running') ? 1_500 : 10_000,
    retry: false,
  });

  const resumeMutation = useMutation({
    mutationFn: (workflowId: string) => aiOperationsService.resumeWorkflow(workflowId),
    onSuccess: (wf) => {
      void queryClient.invalidateQueries({ queryKey: ['workflows'] });
      notify({
        type: 'success',
        title: 'Workflow Resumed from Checkpoint',
        description: `Workflow ${wf.id} status: ${wf.status}`,
      });
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Resume Failed', description: err.message });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="13. Workflow Monitoring"
        description="Inspect LangGraph agent sequences, checkpoints, latencies, token usage, retries, measurable costs, and checkpoint resume."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      {isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : data.length === 0 ? (
        <EmptyState
          icon={<Activity className="h-6 w-6" />}
          title="No Workflow Runs Recorded"
          description="Trigger document extraction, questionnaire auto-fill, or compliance assessment to monitor live checkpoints."
        />
      ) : (
        <div className="space-y-4">
          {data.map((wf) => (
            <AgentTraceViewer
              key={wf.id}
              workflow={wf}
              onResume={(id) => resumeMutation.mutate(id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
