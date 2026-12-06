import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { Activity } from 'lucide-react';
import { AgentTraceViewer } from '@/components/agents';
import { BackendNotice, EmptyState, LoadingSkeleton } from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { aiOperationsService } from '@/services/esgServices';

export function WorkflowsPage() {
  const { selectedCompanyId, reportingYear } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [objective, setObjective] = useState('Assess sustainability disclosures and evidence');
  const [sourceUrls, setSourceUrls] = useState('');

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

  const startMutation = useMutation({
    mutationFn: () =>
      aiOperationsService.startWorkflow({
        company_id: selectedCompanyId,
        objective,
        reporting_year: reportingYear,
        source_urls: sourceUrls
          .split(/\r?\n/)
          .map((url) => url.trim())
          .filter(Boolean),
        report_format: 'PDF',
      }),
    onSuccess: (workflow) => {
      void queryClient.invalidateQueries({ queryKey: ['workflows'] });
      notify({
        type: 'success',
        title: 'ESG workflow started',
        description: `Workflow ${workflow.id} is running.`,
      });
    },
    onError: (err: Error) =>
      notify({ type: 'error', title: 'Workflow start failed', description: err.message }),
  });

  const handleStart = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    startMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="13. Workflow Monitoring"
        description="Inspect LangGraph agent sequences, checkpoints, latencies, token usage, retries, measurable costs, and checkpoint resume."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <form className="space-y-4 rounded-xl border border-border bg-surface p-5" onSubmit={handleStart}>
        <h2 className="text-base font-semibold text-text-main">Run a complete evidence workflow</h2>
        <label className="block space-y-1 text-sm font-medium text-text-main">
          Objective
          <input
            className="w-full rounded-lg border border-border bg-white px-3 py-2 font-normal"
            value={objective}
            onChange={(event) => setObjective(event.target.value)}
            required
            maxLength={500}
          />
        </label>
        <label className="block space-y-1 text-sm font-medium text-text-main">
          Public sustainability source URLs (one per line, optional)
          <textarea
            className="min-h-20 w-full rounded-lg border border-border bg-white px-3 py-2 font-normal"
            value={sourceUrls}
            onChange={(event) => setSourceUrls(event.target.value)}
            placeholder="https://example.com/sustainability-report"
            maxLength={5120}
          />
        </label>
        <p className="text-xs text-text-secondary">
          The workflow runs all 12 registered agents; source pages are fetched only when permitted
          by robots.txt. Web search additionally requires TAVILY_API_KEY.
        </p>
        <button
          className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          type="submit"
          disabled={!selectedCompanyId || startMutation.isPending}
        >
          {startMutation.isPending ? 'Starting…' : 'Start workflow'}
        </button>
      </form>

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
