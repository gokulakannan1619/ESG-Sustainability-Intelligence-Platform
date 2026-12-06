import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { BackendNotice, DataTable, SearchInput, StatusBadge } from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useWorkspace } from '@/hooks/useWorkspace';
import { reportingAdminService } from '@/services/esgServices';
import type { AuditLineageRecord } from '@/types/esg';

export function AuditPage() {
  const { selectedCompanyId } = useWorkspace();
  const [search, setSearch] = useState('');

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['audit-history', selectedCompanyId],
    queryFn: () => reportingAdminService.listAuditHistory(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return data.filter(
      (row) =>
        !q ||
        row.question_text.toLowerCase().includes(q) ||
        row.source_document.toLowerCase().includes(q) ||
        row.workflow_id.toLowerCase().includes(q)
    );
  }, [data, search]);

  const columns = useMemo<ColumnDef<AuditLineageRecord, unknown>[]>(
    () => [
      { accessorKey: 'question_text', header: 'Question' },
      { accessorKey: 'workflow_id', header: 'Workflow' },
      { accessorKey: 'agent_task', header: 'Agent Task' },
      { accessorKey: 'source_document', header: 'Source' },
      { accessorKey: 'evidence_ref', header: 'Evidence Anchor' },
      { accessorKey: 'extracted_metric', header: 'Metric / Calc' },
      {
        accessorKey: 'approval_history',
        header: 'Review History',
        cell: ({ row }) =>
          row.original.approval_history.length > 0
            ? row.original.approval_history
                .map(
                  (entry) =>
                    `${entry.decision} · ${entry.reviewer_name ?? 'Reviewer'} · ${entry.created_at}`
                )
                .join('; ')
            : 'No review event',
      },
      {
        accessorKey: 'verification_status',
        header: 'Verification',
        cell: ({ row }) => <StatusBadge label={row.original.verification_status} />,
      },
      {
        accessorKey: 'approval_status',
        header: 'Approval',
        cell: ({ row }) => <StatusBadge label={row.original.approval_status} />,
      },
    ],
    []
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="16. Audit History"
        description="Immutable end-to-end lineage: Question → Workflow → Agent Task → Source → Evidence → Metric → Calculation → Verification → Approval → Final Answer."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <SearchInput
        value={search}
        onChange={setSearch}
        placeholder="Search by question, workflow ID, or source document..."
        className="max-w-md"
      />

      <DataTable
        data={filtered}
        columns={columns}
        isLoading={isLoading}
        emptyTitle="No Audit Lineage Records Yet"
        emptyDescription="Verified and approved ESG answers will display full question-to-source audit trails here."
      />
    </div>
  );
}
