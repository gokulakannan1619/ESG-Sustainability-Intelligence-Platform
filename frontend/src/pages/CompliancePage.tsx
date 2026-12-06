import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import {
  BackendNotice,
  Button,
  Card,
  CardBody,
  DataTable,
  FilterDropdown,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { SUPPORTED_FRAMEWORKS } from '@/constants/frameworks';
import { useWorkspace } from '@/hooks/useWorkspace';
import { complianceConflictsService } from '@/services/esgServices';
import type { ComplianceRequirementResult } from '@/types/esg';

export function CompliancePage() {
  const { selectedCompanyId } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [framework, setFramework] = useState('');
  const [assessment, setAssessment] = useState<{
    id: string;
    requirement_id: string;
    applicable: boolean;
    material: boolean;
    rationale: string;
  } | null>(null);

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['compliance', selectedCompanyId, framework],
    queryFn: () => complianceConflictsService.listCompliance(selectedCompanyId, framework),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const assessmentMutation = useMutation({
    mutationFn: () => {
      if (!assessment) throw new Error('Select a compliance requirement first.');
      return complianceConflictsService.updateAssessment(assessment.id, {
        applicable: assessment.applicable,
        material: assessment.material,
        rationale: assessment.rationale,
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['compliance', selectedCompanyId] });
      setAssessment(null);
      notify({ type: 'success', title: 'Compliance assessment saved' });
    },
    onError: (error: Error) => {
      notify({ type: 'error', title: 'Assessment failed', description: error.message });
    },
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
      {
        id: 'assessment',
        header: 'Assessment',
        cell: ({ row }) => (
          <Button
            size="sm"
            variant="secondary"
            onClick={() =>
              setAssessment({
                id: row.original.id,
                requirement_id: row.original.requirement_id,
                applicable: row.original.applicable,
                material: row.original.material,
                rationale: '',
              })
            }
          >
            Configure
          </Button>
        ),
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

      {assessment ? (
        <Card>
          <CardBody className="grid gap-4 md:grid-cols-4">
            <div className="md:col-span-4">
              <h2 className="text-sm font-semibold text-text-main">
                Assess {assessment.requirement_id}
              </h2>
              <p className="mt-1 text-xs text-text-secondary">
                Record human applicability and materiality decisions with a rationale. Missing
                evidence alone is not a non-compliance finding.
              </p>
            </div>
            <label className="text-xs font-medium text-text-main">
              Applicable
              <select
                value={assessment.applicable ? 'yes' : 'no'}
                onChange={(event) =>
                  setAssessment({ ...assessment, applicable: event.target.value === 'yes' })
                }
                className="mt-1 h-9 w-full rounded-lg border border-border bg-card px-2.5 text-sm"
              >
                <option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
            </label>
            <label className="text-xs font-medium text-text-main">
              Material
              <select
                value={assessment.material ? 'yes' : 'no'}
                onChange={(event) =>
                  setAssessment({ ...assessment, material: event.target.value === 'yes' })
                }
                className="mt-1 h-9 w-full rounded-lg border border-border bg-card px-2.5 text-sm"
              >
                <option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
            </label>
            <label className="text-xs font-medium text-text-main md:col-span-2">
              Rationale (required)
              <textarea
                value={assessment.rationale}
                onChange={(event) =>
                  setAssessment({ ...assessment, rationale: event.target.value })
                }
                rows={2}
                className="mt-1 w-full rounded-lg border border-border bg-card p-2 text-sm"
              />
            </label>
            <div className="flex gap-2 md:col-span-4">
              <Button
                disabled={!assessment.rationale.trim()}
                loading={assessmentMutation.isPending}
                onClick={() => assessmentMutation.mutate()}
              >
                Save Assessment
              </Button>
              <Button variant="secondary" onClick={() => setAssessment(null)}>
                Cancel
              </Button>
            </div>
          </CardBody>
        </Card>
      ) : null}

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
