import { useMemo } from 'react';
import type { ColumnDef } from '@tanstack/react-table';
import { Eye, RotateCcw } from 'lucide-react';
import { Button, DataTable, StatusBadge } from '@/components/common';
import type { ESGDocument } from '@/types/esg';

interface DocumentTableProps {
  documents: ESGDocument[];
  isLoading?: boolean;
  onRetry: (id: string) => void;
  onPreview: (doc: ESGDocument) => void;
}

export function DocumentTable({
  documents,
  isLoading = false,
  onRetry,
  onPreview,
}: DocumentTableProps) {
  const columns = useMemo<ColumnDef<ESGDocument, unknown>[]>(
    () => [
      { accessorKey: 'filename', header: 'Document Name' },
      { accessorKey: 'document_type', header: 'Format' },
      { accessorKey: 'reporting_year', header: 'Year' },
      {
        accessorKey: 'file_size_bytes',
        header: 'Size',
        cell: ({ row }) => `${(row.original.file_size_bytes / 1024).toFixed(1)} KB`,
      },
      {
        accessorKey: 'status',
        header: 'Status',
        cell: ({ row }) => (
          <div className="space-y-1">
            <StatusBadge label={row.original.status} />
            {row.original.status === 'failed' && row.original.error_message ? (
              <p
                className="max-w-xs truncate text-xs text-red-600"
                title={row.original.error_message}
              >
                {row.original.error_message}
              </p>
            ) : null}
          </div>
        ),
      },
      {
        accessorKey: 'progress_pct',
        header: 'Progress',
        cell: ({ row }) => `${row.original.progress_pct}%`,
      },
      {
        id: 'actions',
        header: 'Actions',
        cell: ({ row }) => (
          <div className="flex items-center gap-1.5">
            <Button
              variant="ghost"
              size="sm"
              icon={<Eye className="h-3.5 w-3.5" />}
              onClick={() => onPreview(row.original)}
            >
              Inspect
            </Button>
            {row.original.status === 'failed' ? (
              <Button
                variant="outline"
                size="sm"
                icon={<RotateCcw className="h-3.5 w-3.5" />}
                onClick={() => onRetry(row.original.id)}
              >
                Retry
              </Button>
            ) : null}
          </div>
        ),
      },
    ],
    [onPreview, onRetry]
  );

  return (
    <DataTable
      data={documents}
      columns={columns}
      isLoading={isLoading}
      emptyTitle="No Documents Uploaded"
      emptyDescription="Upload PDF, scanned PDF, Excel, Word, or image files above to start extraction."
    />
  );
}
