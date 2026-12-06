import { useMemo } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import {
  BackendNotice,
  Button,
  Card,
  CardBody,
  CardHeader,
  DataTable,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { reportingAdminService } from '@/services/esgServices';
import type { ESGReportRecord } from '@/types/esg';

const REPORT_SECTIONS = [
  'Company Profile & Reporting Period',
  'Executive Summary',
  'Environmental, Social & Governance Metrics',
  'Scope 1, 2 & 3 Emissions Ledger',
  'Compliance Findings & Missing Disclosures',
  'Conflicts & Evidence References',
  'Human Approval History',
];

export function ReportsPage() {
  const { selectedCompanyId, reportingYear } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['reports', selectedCompanyId],
    queryFn: () => reportingAdminService.listReports(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const generateMutation = useMutation({
    mutationFn: (format: 'PDF' | 'Excel') =>
      reportingAdminService.generateReport({
        company_id: selectedCompanyId,
        reporting_year: reportingYear,
        format,
      }),
    onSuccess: (report) => {
      void queryClient.invalidateQueries({ queryKey: ['reports'] });
      notify({
        type: 'success',
        title: `${report.format} Report Generated`,
        description: `Version ${report.version}`,
      });
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Report Generation Failed', description: err.message });
    },
  });

  const columns = useMemo<ColumnDef<ESGReportRecord, unknown>[]>(
    () => [
      { accessorKey: 'title', header: 'Report Title' },
      { accessorKey: 'format', header: 'Format' },
      { accessorKey: 'reporting_year', header: 'Year' },
      { accessorKey: 'version', header: 'Version' },
      {
        accessorKey: 'status',
        header: 'Status',
        cell: ({ row }) => <StatusBadge label={row.original.status} />,
      },
      { accessorKey: 'generated_at', header: 'Generated At' },
      {
        id: 'download',
        header: 'Download',
        cell: ({ row }) => (
          <a
            href={row.original.download_url}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline"
          >
            <Download className="h-3.5 w-3.5" /> Download
          </a>
        ),
      },
    ],
    []
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="15. Reports Center"
        description="Generate auditable PDF (ReportLab) and Excel (openpyxl) sustainability disclosures for the active reporting period."
        actions={
          <>
            <Button
              variant="outline"
              icon={<FileSpreadsheet className="h-4 w-4" />}
              loading={generateMutation.isPending}
              onClick={() => generateMutation.mutate('Excel')}
            >
              Generate Excel
            </Button>
            <Button
              icon={<FileText className="h-4 w-4" />}
              loading={generateMutation.isPending}
              onClick={() => generateMutation.mutate('PDF')}
            >
              Generate PDF
            </Button>
          </>
        }
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <Card>
        <CardHeader
          title="Included Report Sections"
          subtitle={`Configured for FY ${reportingYear}`}
        />
        <CardBody className="flex flex-wrap gap-2">
          {REPORT_SECTIONS.map((section) => (
            <StatusBadge key={section} label={section} tone="teal" dot={false} />
          ))}
        </CardBody>
      </Card>

      <DataTable
        data={data}
        columns={columns}
        isLoading={isLoading}
        emptyTitle="No Reports Generated Yet"
        emptyDescription="Generate a PDF or Excel sustainability report above to download and track versions."
      />
    </div>
  );
}
