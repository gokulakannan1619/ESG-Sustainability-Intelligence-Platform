import { StatusBadge } from '@/components/common';

interface AgentStatusBadgeProps {
  status: 'Registered' | 'Disabled' | 'running' | 'completed' | 'failed' | 'queued' | 'paused';
}

export function AgentStatusBadge({ status }: AgentStatusBadgeProps) {
  return <StatusBadge label={status} />;
}
