import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import {
  BackendNotice,
  DataTable,
  FilterDropdown,
  SearchInput,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { AGENT_CATALOG } from '@/constants/agents';
import { aiOperationsService } from '@/services/esgServices';
import type { ExecutionLogEntry } from '@/types/esg';

export function LogsPage() {
  const [level, setLevel] = useState('');
  const [agentName, setAgentName] = useState('');
  const [search, setSearch] = useState('');

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['execution-logs', level, agentName],
    queryFn: () =>
      aiOperationsService.listLogs({
        level: level || undefined,
        agent_name: agentName || undefined,
      }),
    refetchInterval: 5000,
    retry: false,
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return data.filter(
      (entry) =>
        !q ||
        entry.message.toLowerCase().includes(q) ||
        entry.workflow_id.toLowerCase().includes(q)
    );
  }, [data, search]);

  const columns = useMemo<ColumnDef<ExecutionLogEntry, unknown>[]>(
    () => [
      { accessorKey: 'timestamp', header: 'Timestamp' },
      {
        accessorKey: 'level',
        header: 'Level',
        cell: ({ row }) => (
          <StatusBadge
            label={row.original.level}
            tone={
              row.original.level === 'ERROR'
                ? 'danger'
                : row.original.level === 'WARNING'
                  ? 'warning'
                  : 'info'
            }
          />
        ),
      },
      { accessorKey: 'log_type', header: 'Category' },
      { accessorKey: 'workflow_id', header: 'Workflow' },
      { accessorKey: 'agent_name', header: 'Agent' },
      { accessorKey: 'message', header: 'Message' },
      {
        accessorKey: 'duration_ms',
        header: 'Duration',
        cell: ({ row }) =>
          row.original.duration_ms != null ? `${row.original.duration_ms} ms` : '—',
      },
    ],
    []
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="14. Execution Logs"
        description="Structured agent, workflow, tool execution, and error logs with search and filtering."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Search message or workflow ID..."
          className="w-72"
        />
        <FilterDropdown
          ariaLabel="Filter log level"
          value={level}
          onChange={setLevel}
          placeholder="All Levels"
          options={[
            { value: 'INFO', label: 'INFO' },
            { value: 'WARNING', label: 'WARNING' },
            { value: 'ERROR', label: 'ERROR' },
          ]}
        />
        <FilterDropdown
          ariaLabel="Filter agent"
          value={agentName}
          onChange={setAgentName}
          placeholder="All Agents"
          options={AGENT_CATALOG.map((a) => ({ value: a.name, label: a.name }))}
        />
      </div>

      <DataTable
        data={filtered}
        columns={columns}
        isLoading={isLoading}
        emptyTitle="No Execution Logs Found"
        emptyDescription="Structured agent, workflow, and tool execution logs will stream here during backend runs."
      />
    </div>
  );
}
