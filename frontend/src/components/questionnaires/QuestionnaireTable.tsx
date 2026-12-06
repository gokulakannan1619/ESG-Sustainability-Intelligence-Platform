import { useMemo } from 'react';
import type { ColumnDef } from '@tanstack/react-table';
import { Play, ClipboardCheck } from 'lucide-react';
import { Button, DataTable, StatusBadge } from '@/components/common';
import type { Questionnaire } from '@/types/esg';

interface QuestionnaireTableProps {
  questionnaires: Questionnaire[];
  isLoading?: boolean;
  onAutoFill: (id: string) => void;
  onOpenReview: (id: string) => void;
}

export function QuestionnaireTable({
  questionnaires,
  isLoading = false,
  onAutoFill,
  onOpenReview,
}: QuestionnaireTableProps) {
  const columns = useMemo<ColumnDef<Questionnaire, unknown>[]>(
    () => [
      { accessorKey: 'title', header: 'Questionnaire' },
      { accessorKey: 'reporting_year', header: 'Year' },
      {
        id: 'progress',
        header: 'Answered',
        cell: ({ row }) =>
          `${row.original.answered_questions} / ${row.original.total_questions}`,
      },
      {
        accessorKey: 'status',
        header: 'Status',
        cell: ({ row }) => <StatusBadge label={row.original.status} />,
      },
      {
        id: 'actions',
        header: 'Actions',
        cell: ({ row }) => (
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="primary"
              icon={<Play className="h-3.5 w-3.5" />}
              onClick={() => onAutoFill(row.original.id)}
            >
              Auto-Fill
            </Button>
            <Button
              size="sm"
              variant="outline"
              icon={<ClipboardCheck className="h-3.5 w-3.5" />}
              onClick={() => onOpenReview(row.original.id)}
            >
              Review
            </Button>
          </div>
        ),
      },
    ],
    [onAutoFill, onOpenReview]
  );

  return (
    <DataTable
      data={questionnaires}
      columns={columns}
      isLoading={isLoading}
      emptyTitle="No Questionnaires Created or Imported"
      emptyDescription="Create a questionnaire or import an Excel/CSV file (supports 300–1,000+ questions)."
    />
  );
}
