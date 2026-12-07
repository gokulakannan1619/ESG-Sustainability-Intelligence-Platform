import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Calculator } from 'lucide-react';
import {
  BackendNotice,
  Button,
  Card,
  CardBody,
  CardHeader,
  DataTable,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { calculationsService } from '@/services/esgServices';
import type { CalculationRecord, EmissionFactor } from '@/types/esg';

const PREVIEW_UNIT_CONVERSIONS: Record<string, number> = {
  'kwh:mwh': 0.001,
  'mwh:kwh': 1000,
  'gwh:mwh': 1000,
  'l:kl': 0.001,
  'kl:l': 1000,
  'kg:tonne': 0.001,
  'tonne:kg': 1000,
  'tonnes:tonne': 1,
};

function factorMatchesScope(factor: EmissionFactor, scope: CalculationRecord['scope']) {
  const expectedScope = scope.startsWith('Scope 2') ? 'Scope 2' : scope;
  if (factor.scope !== expectedScope) return false;
  if (!scope.startsWith('Scope 2')) return true;

  const isMarketBased = `${factor.name} ${factor.category}`.toLowerCase().includes('market-based');
  return scope === 'Scope 2 Market-Based' ? isMarketBased : !isMarketBased;
}

function convertForPreview(value: number, fromUnit: string, toUnit: string) {
  const from = fromUnit.trim().toLowerCase();
  const to = toUnit.trim().toLowerCase();
  if (from === to) return value;
  const multiplier = PREVIEW_UNIT_CONVERSIONS[`${from}:${to}`];
  return multiplier === undefined ? null : value * multiplier;
}

export function CarbonCalculatorPage() {
  const { selectedCompanyId, reportingYear } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [scope, setScope] = useState<CalculationRecord['scope']>('Scope 1');
  const [category, setCategory] = useState('Stationary Combustion');
  const [activityData, setActivityData] = useState<number>(0);
  const [activityUnit, setActivityUnit] = useState('MWh');
  const [factorId, setFactorId] = useState('');

  const factorsQuery = useQuery({
    queryKey: ['emission-factors'],
    queryFn: calculationsService.listFactors,
    retry: false,
  });

  const historyQuery = useQuery({
    queryKey: ['calculations-history', selectedCompanyId],
    queryFn: () => calculationsService.listHistory(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const availableFactors = useMemo(
    () =>
      (factorsQuery.data ?? []).filter((factor) => {
        const startsBeforeYearEnds = factor.effective_from <= `${reportingYear}-12-31`;
        const endsAfterYearStarts =
          !factor.effective_to || factor.effective_to >= `${reportingYear}-01-01`;
        return (
          factorMatchesScope(factor, scope) && startsBeforeYearEnds && endsAfterYearStarts
        );
      }),
    [factorsQuery.data, reportingYear, scope]
  );
  const selectedFactor = availableFactors.find((factor) => factor.id === factorId);
  const convertedActivity = selectedFactor
    ? convertForPreview(activityData, activityUnit, selectedFactor.activity_unit)
    : null;

  const runMutation = useMutation({
    mutationFn: () =>
      calculationsService.runCalculation({
        company_id: selectedCompanyId,
        scope,
        category,
        activity_data: activityData,
        activity_unit: activityUnit,
        emission_factor_id: factorId,
        reporting_year: reportingYear,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['calculations-history'] });
      notify({ type: 'success', title: 'Deterministic Calculation Recorded' });
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Calculation Failed', description: err.message });
    },
  });

  const columns = useMemo<ColumnDef<CalculationRecord, unknown>[]>(
    () => [
      { accessorKey: 'scope', header: 'Scope' },
      { accessorKey: 'category', header: 'Category' },
      {
        id: 'activity',
        header: 'Activity Data',
        cell: ({ row }) => `${row.original.activity_data} ${row.original.activity_unit}`,
      },
      {
        id: 'factor',
        header: 'Emission Factor',
        cell: ({ row }) =>
          `${row.original.emission_factor_value} (${row.original.factor_source} ${row.original.factor_version})`,
      },
      {
        id: 'result',
        header: 'Result',
        cell: ({ row }) => `${row.original.result_tco2e.toFixed(4)} ${row.original.result_unit}`,
      },
      { accessorKey: 'reporting_year', header: 'Year' },
    ],
    []
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="09. Carbon Calculator"
        description="Deterministic Python emissions ledger: Emissions = Activity Data × Versioned Emission Factor."
      />

      {factorsQuery.isError || historyQuery.isError ? (
        <BackendNotice
          onRetry={() => {
            void factorsQuery.refetch();
            void historyQuery.refetch();
          }}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Execute Deterministic Calculation"
          subtitle="Emission factors are loaded exclusively from versioned backend registries (never invented by LLM)"
          action={<Calculator className="h-4 w-4 text-primary" />}
        />
        <CardBody className="grid grid-cols-1 gap-4 md:grid-cols-5">
          <div>
            <label className="block text-xs font-medium text-text-main">Scope</label>
            <select
              value={scope}
              onChange={(e) => {
                setScope(e.target.value as CalculationRecord['scope']);
                setFactorId('');
              }}
              className="mt-1 h-9 w-full rounded-lg border border-border bg-card px-2.5 text-sm"
            >
              <option value="Scope 1">Scope 1</option>
              <option value="Scope 2 Location-Based">Scope 2 Location-Based</option>
              <option value="Scope 2 Market-Based">Scope 2 Market-Based</option>
              <option value="Scope 3">Scope 3</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-text-main">Category</label>
            <input
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-text-main">Activity Data</label>
            <input
              type="number"
              min={0}
              step="any"
              value={activityData}
              onChange={(e) => setActivityData(Number(e.target.value))}
              className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-text-main">Unit</label>
            <input
              value={activityUnit}
              onChange={(e) => setActivityUnit(e.target.value)}
              className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-text-main">Emission Factor</label>
            <select
              value={factorId}
              onChange={(e) => {
                const nextId = e.target.value;
                setFactorId(nextId);
                const chosen = availableFactors.find((f) => f.id === nextId);
                if (chosen) {
                  setCategory(chosen.category);
                  if (convertForPreview(1, activityUnit, chosen.activity_unit) === null) {
                    setActivityUnit(chosen.activity_unit);
                  }
                }
              }}
              className="mt-1 h-9 w-full rounded-lg border border-border bg-card px-2.5 text-sm"
            >
              <option value="">Select versioned factor...</option>
              {availableFactors.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name} · {f.version} ({f.factor_value} {f.factor_unit})
                </option>
              ))}
              {availableFactors.length === 0 ? (
                <option value="" disabled>
                  No configured factor for this scope and year
                </option>
              ) : null}
            </select>
          </div>

          <div className="md:col-span-5 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3 text-xs">
            <span className="text-text-secondary">
              Formula Preview:{' '}
              <strong className="text-text-main">
                {selectedFactor
                  ? convertedActivity === null
                    ? `Unit conversion from ${activityUnit} to ${selectedFactor.activity_unit} is not configured`
                    : `${activityData} ${activityUnit} → ${convertedActivity} ${selectedFactor.activity_unit} × ${selectedFactor.factor_value} = ${(
                        convertedActivity * selectedFactor.factor_value
                      ).toFixed(4)} tCO2e (${selectedFactor.source} ${selectedFactor.version})`
                  : 'Select an authoritative emission factor to preview'}
              </strong>
            </span>
            <Button
              disabled={!factorId || activityData <= 0 || convertedActivity === null}
              loading={runMutation.isPending}
              onClick={() => runMutation.mutate()}
            >
              Run Python Calculation
            </Button>
          </div>
        </CardBody>
      </Card>

      <DataTable
        data={historyQuery.data ?? []}
        columns={columns}
        isLoading={historyQuery.isLoading}
        emptyTitle="No Calculation History"
        emptyDescription="Executed deterministic Scope 1, Scope 2, and Scope 3 calculations will appear here."
      />
    </div>
  );
}
