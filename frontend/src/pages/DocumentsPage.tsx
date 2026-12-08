import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { BackendNotice, FilterDropdown, SearchInput } from '@/components/common';
import { DocumentTable, DocumentUploader } from '@/components/documents';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { aiOperationsService, documentsService } from '@/services/esgServices';

export function DocumentsPage() {
  const { selectedCompanyId, reportingYear } = useWorkspace();
  const { notify } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const {
    data = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['documents', selectedCompanyId, statusFilter],
    queryFn: () => documentsService.list(selectedCompanyId, statusFilter),
    enabled: Boolean(selectedCompanyId),
    retry: false,
    refetchInterval: (query) =>
      query.state.data?.some((doc) => doc.status === 'uploaded' || doc.status === 'processing')
        ? 2_000
        : false,
  });

  const uploadMutation = useMutation({
    mutationFn: async ({ files, year }: { files: File[]; year: number }) => {
      for (const file of files) {
        const fd = new FormData();
        fd.append('file', file);
        fd.append('company_id', selectedCompanyId);
        fd.append('reporting_year', String(year));
        await documentsService.upload(fd);
      }
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['documents'] });
      void queryClient.invalidateQueries({ queryKey: ['esg-metrics'] });
      void queryClient.invalidateQueries({ queryKey: ['metrics'] });
      void queryClient.invalidateQueries({ queryKey: ['conflicts'] });
      void queryClient.invalidateQueries({ queryKey: ['evidence'] });
      void aiOperationsService
        .startWorkflow({
          company_id: selectedCompanyId,
          objective: `Process newly uploaded ESG document(s) for FY ${reportingYear}`,
          reporting_year: reportingYear,
          source_urls: [],
          report_format: 'PDF',
        })
        .then(() => {
          void queryClient.invalidateQueries({ queryKey: ['workflows'] });
          void queryClient.invalidateQueries({ queryKey: ['agents'] });
        })
        .catch(() => undefined);
      notify({
        type: 'success',
        title: 'Documents Uploaded & 12-Agent Pipeline Triggered',
      });
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Upload Failed', description: err.message });
    },
  });

  const retryMutation = useMutation({
    mutationFn: (id: string) => documentsService.retry(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['documents'] });
      void queryClient.invalidateQueries({ queryKey: ['esg-metrics'] });
      void queryClient.invalidateQueries({ queryKey: ['conflicts'] });
      void queryClient.invalidateQueries({ queryKey: ['evidence'] });
      notify({ type: 'info', title: 'Reprocessing Queued' });
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Retry Failed', description: err.message });
    },
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return data.filter((doc) => !q || doc.filename.toLowerCase().includes(q));
  }, [data, search]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="04. Document Intelligence Center"
        description="Upload digital PDFs, scanned PDFs (OCR), Excel workbooks, Word documents, and images for extraction."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <DocumentUploader
        defaultYear={reportingYear}
        isUploading={uploadMutation.isPending}
        onUpload={(files, year) => uploadMutation.mutate({ files, year })}
      />

      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Search filenames..."
          className="w-72"
        />
        <FilterDropdown
          ariaLabel="Filter document status"
          value={statusFilter}
          onChange={setStatusFilter}
          placeholder="All Statuses"
          options={[
            { value: 'uploaded', label: 'Uploaded' },
            { value: 'processing', label: 'Processing' },
            { value: 'processed', label: 'Processed' },
            { value: 'failed', label: 'Failed' },
          ]}
        />
      </div>

      <DocumentTable
        documents={filtered}
        isLoading={isLoading}
        onRetry={(id) => retryMutation.mutate(id)}
        onPreview={(doc) => navigate(`/evidence-viewer?doc=${encodeURIComponent(doc.id)}`)}
      />
    </div>
  );
}
