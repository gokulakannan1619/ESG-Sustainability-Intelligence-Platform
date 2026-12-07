import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle } from 'lucide-react';
import {
  BackendNotice,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  LoadingSkeleton,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { complianceConflictsService } from '@/services/esgServices';
import type { ConflictSide } from '@/types/esg';

function ConflictSidePanel({ label, side }: { label: string; side: ConflictSide }) {
  return (
    <div className="rounded-lg border border-border bg-workspace/60 p-3.5 text-xs space-y-1.5">
      <div className="flex items-center justify-between">
        <span className="font-semibold text-text-main">{label}</span>
        <StatusBadge label={side.data_quality} tone={side.data_quality === 'Actual' ? 'teal' : 'warning'} />
      </div>
      <p className="text-base font-semibold text-text-main">
        {side.value} {side.unit}
      </p>
      <p className="text-text-secondary">
        Year: {side.reporting_year} · Facility: {side.facility_name}
      </p>
      <p className="text-text-secondary">Boundary: {side.boundary}</p>
      <p className="text-text-secondary">
        Source: {side.source_name} ({side.reference})
      </p>
    </div>
  );
}

export function ConflictsPage() {
  const { selectedCompanyId } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [explanations, setExplanations] = useState<Record<string, string>>({});

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['conflicts', selectedCompanyId],
    queryFn: () => complianceConflictsService.listConflicts(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    refetchInterval: 5000,
    retry: false,
  });

  const resolveMutation = useMutation({
    mutationFn: ({
      conflictId,
      action,
      explanation,
    }: {
      conflictId: string;
      action: 'Investigate' | 'Request Evidence' | 'Escalate' | 'Resolve';
      explanation: string;
    }) => complianceConflictsService.resolveConflict(conflictId, { action, explanation }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['conflicts'] });
      notify({ type: 'success', title: 'Conflict Decision Recorded' });
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Resolution Failed', description: err.message });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="11. Conflict Resolution"
        description="Compare conflicting evidence side-by-side (units, boundaries, facilities, actual vs. estimated). Conflicting values are never silently resolved."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      {isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : data.length === 0 ? (
        <EmptyState
          icon={<AlertTriangle className="h-6 w-6" />}
          title="No Conflicts Detected"
          description="VerificationAgent flags conflicting ESG values here whenever multiple sources disagree."
        />
      ) : (
        <div className="space-y-4">
          {data.map((conflict) => {
            const note = explanations[conflict.id] ?? '';
            return (
              <Card key={conflict.id}>
                <CardHeader
                  title={conflict.metric_name}
                  subtitle={`${conflict.difference_summary} · ${conflict.reason}`}
                  action={<StatusBadge label={conflict.status} />}
                />
                <CardBody className="space-y-4">
                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                    <ConflictSidePanel label="Evidence Source A" side={conflict.left_source} />
                    <ConflictSidePanel label="Evidence Source B" side={conflict.right_source} />
                  </div>

                  <div className="space-y-2 border-t border-border pt-3">
                    <label className="block text-xs font-medium text-text-main">
                      Reviewer Decision Explanation (Required)
                    </label>
                    <textarea
                      rows={2}
                      value={note}
                      onChange={(e) =>
                        setExplanations((prev) => ({ ...prev, [conflict.id]: e.target.value }))
                      }
                      placeholder="Record rationale, boundary verification, or requested evidence..."
                      className="w-full rounded-lg border border-border p-2.5 text-xs"
                    />
                    <div className="flex flex-wrap gap-2">
                      {(['Investigate', 'Request Evidence', 'Escalate', 'Resolve'] as const).map(
                        (action) => (
                          <Button
                            key={action}
                            size="sm"
                            variant={action === 'Resolve' ? 'primary' : 'outline'}
                            disabled={!note.trim()}
                            onClick={() =>
                              resolveMutation.mutate({
                                conflictId: conflict.id,
                                action,
                                explanation: note.trim(),
                              })
                            }
                          >
                            {action}
                          </Button>
                        )
                      )}
                    </div>
                  </div>
                </CardBody>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
