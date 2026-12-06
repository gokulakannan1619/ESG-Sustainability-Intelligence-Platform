import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Link } from 'react-router-dom';
import { datasetsService, metricsEvidenceService } from '@/services/esgServices';
import {
  BackendNotice,
  Card,
  CardBody,
  CardHeader,
  DataTable,
  EmptyState,
  SearchInput,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useWorkspace } from '@/hooks/useWorkspace';
import type { ESGCategory, ExtractedMetric } from '@/types/esg';
import { cn } from '@/utils/cn';

const ESG_DATASET_FILENAME = 'company_esg_financial_dataset.csv';
const DATASET_REFRESH_INTERVAL_MS = 10_000;
const DATASET_COLUMNS = [
  { key: 'CompanyName', label: 'Company' },
  { key: 'Industry', label: 'Industry' },
  { key: 'Region', label: 'Region' },
  { key: 'Year', label: 'Year' },
  { key: 'ESG_Overall', label: 'Overall ESG' },
  { key: 'ESG_Environmental', label: 'Environmental' },
  { key: 'ESG_Social', label: 'Social' },
  { key: 'ESG_Governance', label: 'Governance' },
  { key: 'CarbonEmissions', label: 'Carbon emissions' },
] as const;

const TABS: Array<{ id: ESGCategory; topics: string[] }> = [
  {
    id: 'Environmental',
    topics: ['Scope 1', 'Scope 2', 'Scope 3', 'Electricity', 'Renewable energy', 'Water', 'Waste'],
  },
  {
    id: 'Social',
    topics: [
      'Employee count',
      'Gender diversity',
      'Training',
      'Workplace safety',
      'Turnover',
      'Human rights',
    ],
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

  const datasetQuery = useQuery({
    queryKey: ['csv-datasets'],
    queryFn: datasetsService.list,
    refetchInterval: (query) =>
      query.state.status === 'error' ? false : DATASET_REFRESH_INTERVAL_MS,
    retry: false,
  });
  const esgDataset = datasetQuery.data?.find(
    (dataset) => dataset.filename === ESG_DATASET_FILENAME
  );
  const datasetRowsQuery = useQuery({
    queryKey: ['csv-dataset-rows', esgDataset?.id, 1, ''],
    queryFn: () => {
      if (!esgDataset) throw new Error(`Dataset '${ESG_DATASET_FILENAME}' is unavailable`);
      return datasetsService.getRows(esgDataset.id, { page: 1, page_size: 50, search: '' });
    },
    enabled: Boolean(esgDataset),
    refetchInterval: (query) =>
      query.state.status === 'error' ? false : DATASET_REFRESH_INTERVAL_MS,
    retry: false,
  });

  const {
    data = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['esg-metrics', selectedCompanyId, activeTab, reportingYear],
    queryFn: () =>
      metricsEvidenceService.listMetrics({
        company_id: selectedCompanyId,
        category: activeTab,
        year: reportingYear,
      }),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return data.filter(
      (m) =>
        !q || m.metric_name.toLowerCase().includes(q) || m.document_name.toLowerCase().includes(q)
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

      <Card>
        <CardHeader
          title="Company ESG & Financial Dataset"
          subtitle={
            esgDataset
              ? `${esgDataset.row_count.toLocaleString()} source records · ${ESG_DATASET_FILENAME}`
              : ESG_DATASET_FILENAME
          }
          action={
            <Link to="/datasets" className="text-xs font-medium text-primary hover:underline">
              Browse all CSV data
            </Link>
          }
        />
        <CardBody className="space-y-3">
          <p className="text-xs text-text-secondary">
            Live preview of the source CSV; these records are shown separately from normalized
            metrics extracted from company documents.
          </p>
          {datasetQuery.isError ? (
            <BackendNotice onRetry={() => void datasetQuery.refetch()} />
          ) : null}
          {datasetRowsQuery.isError ? (
            <BackendNotice onRetry={() => void datasetRowsQuery.refetch()} />
          ) : null}
          {datasetQuery.isLoading ? (
            <p className="py-4 text-center text-sm text-text-secondary">Loading ESG dataset…</p>
          ) : !datasetQuery.isError && !esgDataset ? (
            <EmptyState
              title="ESG Source Dataset Not Found"
              description={`Add ${ESG_DATASET_FILENAME} to the data directory to display its records here.`}
            />
          ) : datasetRowsQuery.data?.items.length ? (
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full border-collapse text-left text-sm">
                <thead className="bg-workspace/70 text-xs uppercase text-text-secondary">
                  <tr>
                    {DATASET_COLUMNS.map((column) => (
                      <th key={column.key} className="whitespace-nowrap px-3 py-2 font-semibold">
                        {column.label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {datasetRowsQuery.data.items.slice(0, 10).map((row, rowIndex) => (
                    <tr key={`${row.CompanyID ?? 'record'}-${row.Year ?? rowIndex}`}>
                      {DATASET_COLUMNS.map((column) => (
                        <td key={column.key} className="whitespace-nowrap px-3 py-2 text-text-main">
                          {row[column.key] || '—'}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : !datasetRowsQuery.isLoading && esgDataset ? (
            <EmptyState
              title="No ESG Source Records"
              description="The source CSV is available, but it contains no rows to preview."
            />
          ) : null}
        </CardBody>
      </Card>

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
