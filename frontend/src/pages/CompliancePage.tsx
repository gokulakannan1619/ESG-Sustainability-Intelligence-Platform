import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import {
  BackendNotice,
  DataTable,
  FilterDropdown,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { SUPPORTED_FRAMEWORKS } from '@/constants/frameworks';
import { useWorkspace } from '@/hooks/useWorkspace';
import { complianceConflictsService } from '@/services/esgServices';
import type { ComplianceRequirementResult } from '@/types/esg';

export function CompliancePage() {
  const { selectedCompanyId } = useWorkspace();
  const [framework, setFramework] = useState('');

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['compliance', selectedCompanyId, framework],
    queryFn: () => complianceConflictsService.listCompliance(selectedCompanyId, framework),
    retry: false,
  });

  const columns = useMemo<ColumnDef<ComplianceRequirementResult, unknown>[]>(
    () => [
      { accessorKey: 'framework', header: 'Framework' },
      { accessorKey: 'requirement_id', header: 'Requirement ID' },
      { accessorKey: 'description', header: 'Disclosure Description' },
      {
        accessorKey: 'applicable',
        header: 'Applicable',
        cell: ({ row }) => (row.original.applicable ? 'Yes' : 'No'),
      },
      {
        accessorKey: 'material',
        header: 'Material',
        cell: ({ row }) => (row.original.material ? 'Material' : 'Non-Material'),
      },
      {
        accessorKey: 'evidence_count',
        header: 'Evidence',
        cell: ({ row }) => `${row.original.evidence_count} ref(s)`,
      },
      {
        accessorKey: 'status',
        header: 'Disclosure Status',
        cell: ({ row }) => <StatusBadge label={row.original.status} />,
      },
    ],
    []
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="10. Compliance Center"
        description="Evaluate versioned BRSR, GRI, IFRS S1/S2, ESRS, and GHG Protocol requirements. Missing disclosures are distinguished from non-compliance."
        actions={
          <FilterDropdown
            ariaLabel="Filter framework"
            value={framework}
            onChange={setFramework}
            placeholder="All Frameworks"
            options={SUPPORTED_FRAMEWORKS.map((fw) => ({
              value: fw.id,
              label: `${fw.id} (${fw.version})`,
            }))}
          />
        }
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <div className="flex flex-wrap gap-2">
        {SUPPORTED_FRAMEWORKS.map((fw) => (
          <StatusBadge key={fw.id} label={`${fw.name} · ${fw.version}`} tone="teal" dot={false} />
        ))}
      </div>

      <DataTable
        data={data}
        columns={columns}
        isLoading={isLoading}
        emptyTitle="No Compliance Evaluations Yet"
        emptyDescription="Run ComplianceAgent on verified evidence to assess applicability, materiality, and disclosure completeness."
      />
    </div>
  );
}
