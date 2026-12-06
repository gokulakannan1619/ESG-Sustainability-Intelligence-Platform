import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Link } from 'react-router-dom';
import {
  BackendNotice,
  DataTable,
  SearchInput,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useWorkspace } from '@/hooks/useWorkspace';
import { metricsEvidenceService } from '@/services/esgServices';
import type { ESGCategory, ExtractedMetric } from '@/types/esg';
import { cn } from '@/utils/cn';

const TABS: Array<{ id: ESGCategory; topics: string[] }> = [
  {
    id: 'Environmental',
    topics: ['Scope 1', 'Scope 2', 'Scope 3', 'Electricity', 'Renewable energy', 'Water', 'Waste'],
  },
  {
    id: 'Social',
    topics: ['Employee count', 'Gender diversity', 'Training', 'Workplace safety', 'Turnover', 'Human rights'],
  },
  {
    id: 'Governance',
    topics: ['Board diversity', 'Anti-corruption', 'Ethics', 'Risk management', 'Data protection'],
  },
];

export function ESGMetricsPage() {
  const { selectedCompanyId, reportingYear } = useWorkspace();
  const [activeTab, setActiveTab] = useState<ESGCategory>('Environmental');
  const [search, setSearch] = useState('');

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['esg-metrics', selectedCompanyId, activeTab, reportingYear],
    queryFn: () =>
      metricsEvidenceService.listMetrics({
        company_id: selectedCompanyId,
        category: activeTab,
        year: reportingYear,
      }),
    retry: false,
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return data.filter(
      (m) =>
        !q ||
        m.metric_name.toLowerCase().includes(q) ||
        m.document_name.toLowerCase().includes(q)
    );
  }, [data, search]);

  const columns = useMemo<ColumnDef<ExtractedMetric, unknown>[]>(
    () => [
      { accessorKey: 'metric_name', header: 'Metric' },
      {
        id: 'normalized',
        header: 'Normalized Value',
        cell: ({ row }) => `${row.original.normalized_value} ${row.original.normalized_unit}`,
      },
      {
        id: 'original',
        header: 'Original Value',
        cell: ({ row }) => `${row.original.original_value} ${row.original.original_unit}`,
      },
      { accessorKey: 'reporting_year', header: 'Year' },
      {
        accessorKey: 'facility_name',
        header: 'Facility',
        cell: ({ row }) => row.original.facility_name ?? 'Corporate',
      },
      {
        id: 'evidence',
        header: 'Source Evidence',
        cell: ({ row }) => (
          <Link
            to={`/evidence-viewer?doc=${encodeURIComponent(row.original.document_id)}`}
            className="text-xs font-medium text-primary hover:underline"
          >
            {row.original.document_name}
          </Link>
        ),
      },
    ],
    []
  );

  const activeTopics = TABS.find((t) => t.id === activeTab)?.topics ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="08. ESG Metrics Explorer"
        description="Normalized Environmental, Social, and Governance disclosures with historical comparison and source links."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div className="flex items-center gap-2">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                'rounded-lg px-4 py-2 text-xs font-semibold transition-colors',
                activeTab === tab.id
                  ? 'bg-primary text-white'
                  : 'bg-card border border-border text-text-secondary hover:text-text-main'
              )}
            >
              {tab.id}
            </button>
          ))}
        </div>
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder={`Search ${activeTab} metrics...`}
          className="w-64"
        />
      </div>

      <div className="flex flex-wrap gap-1.5">
        {activeTopics.map((topic) => (
          <StatusBadge key={topic} label={topic} tone="neutral" dot={false} />
        ))}
      </div>

      <DataTable
        data={filtered}
        columns={columns}
        isLoading={isLoading}
        emptyTitle={`No ${activeTab} Metrics Recorded`}
        emptyDescription="Extracted and unit-normalized ESG metrics will appear here once documents are processed."
      />
    </div>
  );
}
