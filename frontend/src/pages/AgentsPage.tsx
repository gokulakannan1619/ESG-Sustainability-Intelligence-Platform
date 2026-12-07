import { useMutation, useQuery } from '@tanstack/react-query';
import { AgentCard } from '@/components/agents';
import { BackendNotice } from '@/components/common';
import { PageHeader } from '@/components/layout';
import { AGENT_CATALOG } from '@/constants/agents';
import { useToast } from '@/hooks/useToast';
import { aiOperationsService } from '@/services/esgServices';

export function AgentsPage() {
  const { notify } = useToast();

  const { data, isError, refetch } = useQuery({
    queryKey: ['agents'],
    queryFn: aiOperationsService.listAgents,
    refetchInterval: 5000,
    retry: false,
  });

  const runMutation = useMutation({
    mutationFn: (agentId: string) =>
      aiOperationsService.runAgent(agentId, `Manual execution test for ${agentId}`),
    onSuccess: (res) =>
      notify({
        type: 'info',
        title: 'Agent Workflow Triggered',
        description: `Workflow ID: ${res.workflow_id}`,
      }),
    onError: (err: Error) =>
      notify({ type: 'error', title: 'Agent Execution Blocked', description: err.message }),
  });

  const agents = data && data.length > 0 ? data : AGENT_CATALOG;

  return (
    <div className="space-y-6">
      <PageHeader
        title="12. AI Agent Center"
        description="12 autonomous LangGraph agent modules with registered tools, structured I/O schemas, and verified execution counts."
        badge={{ label: `${agents.length} Registered Agents`, tone: 'teal' }}
      />

      {isError ? (
        <BackendNotice
          message="Displaying registered agent architecture catalog (0 executions). Connect Flask backend in Phase 11+ to view live run telemetry and trigger executions."
          onRetry={() => void refetch()}
        />
      ) : null}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {agents.map((agent) => (
          <AgentCard
            key={agent.id}
            agent={agent}
            onRunAgent={(id) => runMutation.mutate(id)}
          />
        ))}
      </div>
    </div>
  );
}
