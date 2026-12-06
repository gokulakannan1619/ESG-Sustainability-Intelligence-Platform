import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Database, RefreshCw, Rows3 } from 'lucide-react';
import {
  BackendNotice,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  SearchInput,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { datasetsService } from '@/services/esgServices';

const PAGE_SIZE = 50;
const REFRESH_INTERVAL_MS = 10_000;

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString();
}

export function DatasetExplorerPage() {
  const [selectedId, setSelectedId] = useState('');
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');

  const datasetsQuery = useQuery({
    queryKey: ['csv-datasets'],
    queryFn: datasetsService.list,
    refetchInterval: (query) => (query.state.status === 'error' ? false : REFRESH_INTERVAL_MS),
    refetchIntervalInBackground: true,
    retry: false,
  });
  const datasets = datasetsQuery.data ?? [];
  const selectedDataset =
    datasets.find((dataset) => dataset.id === selectedId) ??
    datasets.find((dataset) => dataset.filename === 'company_esg_financial_dataset.csv') ??
    datasets[0];

  const rowsQuery = useQuery({
    queryKey: ['csv-dataset-rows', selectedDataset?.id, page, search],
    queryFn: () => {
      if (!selectedDataset) throw new Error('Select a CSV dataset before loading its rows');
      return datasetsService.getRows(selectedDataset.id, {
        page,
        page_size: PAGE_SIZE,
        search,
      });
    },
    enabled: Boolean(selectedDataset),
    refetchInterval: (query) => (query.state.status === 'error' ? false : REFRESH_INTERVAL_MS),
    refetchIntervalInBackground: true,
    retry: false,
  });

  const totalRows = datasets.reduce((total, dataset) => total + dataset.row_count, 0);
  const pageCount = Math.max(1, Math.ceil((rowsQuery.data?.total ?? 0) / PAGE_SIZE));
  const hasRequestError = datasetsQuery.isError || rowsQuery.isError;

  return (
    <div className="space-y-6">
      <PageHeader
        title="08A. Live CSV Data Explorer"
        description="Browse every CSV in the local data directory. Dataset rows refresh every 10 seconds and file changes are detected automatically."
        badge={{
          label: hasRequestError
            ? 'Unavailable'
            : rowsQuery.isFetching || datasetsQuery.isFetching
              ? 'Refreshing'
              : 'Live',
          tone: hasRequestError ? 'danger' : 'success',
        }}
      />

      {datasetsQuery.isError ? (
        <BackendNotice onRetry={() => void datasetsQuery.refetch()} />
      ) : null}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader title="CSV Datasets" action={<Database className="h-4 w-4 text-primary" />} />
          <CardBody>
            <p className="text-2xl font-semibold text-text-main">{datasets.length}</p>
            <p className="text-xs text-text-secondary">Discovered from the data directory</p>
          </CardBody>
        </Card>
        <Card>
          <CardHeader
            title="Available Records"
            action={<Rows3 className="h-4 w-4 text-primary" />}
          />
          <CardBody>
            <p className="text-2xl font-semibold text-text-main">{totalRows.toLocaleString()}</p>
            <p className="text-xs text-text-secondary">Rows across all discovered CSV files</p>
          </CardBody>
        </Card>
        <Card>
          <CardHeader
            title="Refresh Frequency"
            action={<RefreshCw className="h-4 w-4 text-primary" />}
          />
          <CardBody>
            <p className="text-2xl font-semibold text-text-main">10 seconds</p>
            <p className="text-xs text-text-secondary">Changes appear without reloading the page</p>
          </CardBody>
        </Card>
      </div>

      {datasetsQuery.isLoading ? (
        <p className="py-8 text-center text-sm text-text-secondary">Loading CSV datasets…</p>
      ) : datasetsQuery.isError && datasets.length === 0 ? null : datasets.length === 0 ? (
        <EmptyState
          title="No CSV Datasets Found"
          description="Place CSV files in the configured data directory and this page will detect them automatically."
        />
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {datasets.map((dataset) => {
            const selected = dataset.id === selectedDataset?.id;
            return (
              <button
                key={dataset.id}
                type="button"
                onClick={() => {
                  setSelectedId(dataset.id);
                  setPage(1);
                  setSearch('');
                }}
                aria-pressed={selected}
                className={`rounded-card border p-4 text-left shadow-card transition-colors ${
                  selected
                    ? 'border-primary bg-primary-light/30'
                    : 'border-border bg-card hover:border-primary/50'
                }`}
              >
                <span className="block truncate text-sm font-semibold text-text-main">
                  {dataset.filename}
                </span>
                <span className="mt-2 block text-xs text-text-secondary">
                  {dataset.row_count.toLocaleString()} rows · {dataset.columns.length} columns ·{' '}
                  {formatBytes(dataset.size_bytes)}
                </span>
                <span className="mt-1 block text-xs text-text-secondary">
                  Updated {formatDate(dataset.modified_at)}
                </span>
              </button>
            );
          })}
        </div>
      )}

      {selectedDataset ? (
        <Card>
          <CardHeader
            title={selectedDataset.filename}
            subtitle={`${selectedDataset.row_count.toLocaleString()} records · ${selectedDataset.columns.length} columns`}
          />
          <CardBody className="space-y-4">
            {rowsQuery.isError ? <BackendNotice onRetry={() => void rowsQuery.refetch()} /> : null}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <SearchInput
                value={search}
                onChange={(value) => {
                  setSearch(value);
                  setPage(1);
                }}
                placeholder="Search rows..."
                className="w-72"
              />
              <p className="text-xs text-text-secondary" aria-live="polite">
                {rowsQuery.isFetching
                  ? 'Refreshing live data…'
                  : `Last file update: ${formatDate(rowsQuery.data?.modified_at ?? selectedDataset.modified_at)}`}
              </p>
            </div>

            {rowsQuery.isLoading ? (
              <div className="py-8 text-center text-sm text-text-secondary">Loading CSV rows…</div>
            ) : rowsQuery.data?.items.length ? (
              <>
                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full border-collapse text-left text-sm">
                    <thead className="bg-workspace/70 text-xs uppercase text-text-secondary">
                      <tr>
                        {rowsQuery.data.columns.map((column) => (
                          <th key={column} className="whitespace-nowrap px-3 py-2 font-semibold">
                            {column}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {rowsQuery.data.items.map((row, rowIndex) => (
                        <tr key={`${page}-${rowIndex}`} className="hover:bg-workspace/50">
                          {rowsQuery.data!.columns.map((column) => (
                            <td
                              key={column}
                              className="max-w-80 break-words px-3 py-2 text-text-main"
                            >
                              {row[column] || '—'}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="flex items-center justify-between gap-3 text-xs text-text-secondary">
                  <span>
                    {rowsQuery.data.total.toLocaleString()} matching records · Page {page} of{' '}
                    {pageCount}
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={page <= 1}
                      onClick={() => setPage((current) => current - 1)}
                      className="rounded border border-border px-3 py-1.5 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      Previous
                    </button>
                    <button
                      type="button"
                      disabled={page >= pageCount}
                      onClick={() => setPage((current) => current + 1)}
                      className="rounded border border-border px-3 py-1.5 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      Next
                    </button>
                  </div>
                </div>
              </>
            ) : rowsQuery.isError ? null : (
              <EmptyState
                title="No Matching Rows"
                description="Try another search term or select a different CSV dataset."
              />
            )}
          </CardBody>
        </Card>
      ) : null}
    </div>
  );
}
