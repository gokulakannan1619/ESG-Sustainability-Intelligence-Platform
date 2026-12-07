import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { Activity } from 'lucide-react';
import { AgentTraceViewer } from '@/components/agents';
import { BackendNotice, EmptyState, FilterDropdown, LoadingSkeleton } from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { aiOperationsService, companiesService } from '@/services/esgServices';

const NEW_COMPANY_OPTION = '__new__';

export function WorkflowsPage() {
  const { companies, selectedCompanyId, setSelectedCompanyId, reportingYear } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [objective, setObjective] = useState('Assess sustainability disclosures and evidence');
  const [sourceUrls, setSourceUrls] = useState('');
  const [scopeFilter, setScopeFilter] = useState<'all' | 'company'>('all');
  const [targetCompanyId, setTargetCompanyId] = useState('');
  const [newCompanyName, setNewCompanyName] = useState('');
  const [newCompanyIndustry, setNewCompanyIndustry] = useState('Technology');
  const [newCompanyLocation, setNewCompanyLocation] = useState('India');
  const isCreatingNew = targetCompanyId === NEW_COMPANY_OPTION;
  const activeTargetCompanyId = isCreatingNew ? NEW_COMPANY_OPTION : targetCompanyId || selectedCompanyId;

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['workflows', scopeFilter, selectedCompanyId],
    queryFn: () =>
      aiOperationsService.listWorkflows(scopeFilter === 'company' ? selectedCompanyId : undefined),
    enabled: scopeFilter === 'all' || Boolean(selectedCompanyId),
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
    mutationFn: async () => {
      let companyIdToRun = activeTargetCompanyId;
      if (isCreatingNew) {
        const trimmedName = newCompanyName.trim();
        if (trimmedName.length < 2) {
          throw new Error('Enter a new company name (at least 2 characters).');
        }
        const created = await companiesService.create({
          name: trimmedName,
          industry: newCompanyIndustry.trim() || 'Enterprise',
          location: newCompanyLocation.trim() || 'India',
          reporting_period: `FY ${reportingYear}`,
          frameworks: ['BRSR', 'GRI', 'GHG Protocol'],
        });
        companyIdToRun = created.id;
        void queryClient.invalidateQueries({ queryKey: ['companies'] });
      }
      const workflow = await aiOperationsService.startWorkflow({
        company_id: companyIdToRun,
        objective,
        reporting_year: reportingYear,
        source_urls: sourceUrls
          .split(/\r?\n/)
          .map((url) => url.trim())
          .filter(Boolean),
        report_format: 'PDF',
      });
      return { workflow, companyIdToRun };
    },
    onSuccess: ({ workflow, companyIdToRun }) => {
      if (companyIdToRun) {
        setTargetCompanyId(companyIdToRun);
        setSelectedCompanyId(companyIdToRun);
      }
      if (isCreatingNew) {
        setNewCompanyName('');
      }
      for (const key of [
        'companies',
        'workflows',
        'evidence-search',
        'metrics',
        'compliance',
        'conflicts',
        'reports',
        'audit',
        'agents',
        'execution-logs',
        'dashboard-summary',
      ]) {
        void queryClient.invalidateQueries({ queryKey: [key] });
      }
      notify({
        type: 'success',
        title: 'ESG workflow started',
        description: `Workflow ${workflow.id} is running all 12 agents.`,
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
        actions={
          <FilterDropdown
            ariaLabel="Filter workflow company scope"
            value={scopeFilter}
            onChange={(val) => setScopeFilter(val === 'company' ? 'company' : 'all')}
            placeholder="All Companies"
            options={[
              { value: 'all', label: 'All Companies' },
              { value: 'company', label: 'Selected Company Only' },
            ]}
          />
        }
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <form className="space-y-4 rounded-xl border border-border bg-surface p-5" onSubmit={handleStart}>
        <h2 className="text-base font-semibold text-text-main">Run a complete evidence workflow</h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <label className="block space-y-1 text-sm font-medium text-text-main">
            Target Company
            <select
              aria-label="Target company for workflow"
              className="w-full rounded-lg border border-border bg-white px-3 py-2 font-normal"
              value={activeTargetCompanyId}
              onChange={(event) => {
                const next = event.target.value;
                setTargetCompanyId(next);
                if (next !== NEW_COMPANY_OPTION) {
                  setSelectedCompanyId(next);
                }
              }}
              required
            >
              <option value={NEW_COMPANY_OPTION}>+ Create New Company...</option>
              {companies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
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
        </div>
        {isCreatingNew ? (
          <div className="grid grid-cols-1 gap-4 rounded-lg border border-teal-200 bg-teal-50/40 p-3 md:grid-cols-3">
            <label className="block space-y-1 text-xs font-medium text-text-main">
              New Company Name *
              <input
                className="w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal"
                value={newCompanyName}
                onChange={(event) => setNewCompanyName(event.target.value)}
                placeholder="e.g., Google LLC or Zoho Corp"
                required
              />
            </label>
            <label className="block space-y-1 text-xs font-medium text-text-main">
              Industry
              <input
                className="w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal"
                value={newCompanyIndustry}
                onChange={(event) => setNewCompanyIndustry(event.target.value)}
                placeholder="e.g., Technology"
              />
            </label>
            <label className="block space-y-1 text-xs font-medium text-text-main">
              Location
              <input
                className="w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal"
                value={newCompanyLocation}
                onChange={(event) => setNewCompanyLocation(event.target.value)}
                placeholder="e.g., Bengaluru, India"
              />
            </label>
          </div>
        ) : null}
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
          disabled={!activeTargetCompanyId || startMutation.isPending}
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
