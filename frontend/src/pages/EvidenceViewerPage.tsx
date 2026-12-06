import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { BackendNotice, FilterDropdown } from '@/components/common';
import { DocumentPreview, EvidencePanel } from '@/components/documents';
import { PageHeader } from '@/components/layout';
import { useWorkspace } from '@/hooks/useWorkspace';
import { documentsService } from '@/services/esgServices';

export function EvidenceViewerPage() {
  const { selectedCompanyId } = useWorkspace();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedDocId = searchParams.get('doc') ?? '';
  const [anchorLabel, setAnchorLabel] = useState<string>('');

  const docsQuery = useQuery({
    queryKey: ['documents', selectedCompanyId],
    queryFn: () => documentsService.list(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const activeDoc =
    (docsQuery.data ?? []).find((d) => d.id === selectedDocId) ?? docsQuery.data?.[0] ?? null;

  const metricsQuery = useQuery({
    queryKey: ['document-metrics', activeDoc?.id],
    queryFn: () => documentsService.getExtractedMetrics(activeDoc!.id),
    enabled: Boolean(activeDoc?.id),
    retry: false,
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="05. Document Evidence Viewer"
        description="Split-screen verification between original sustainability source files and extracted ESG metrics."
        actions={
          <FilterDropdown
            ariaLabel="Select document to inspect"
            value={activeDoc?.id ?? ''}
            onChange={(val) => setSearchParams(val ? { doc: val } : {})}
            placeholder="Select Document"
            options={(docsQuery.data ?? []).map((d) => ({ value: d.id, label: d.filename }))}
          />
        }
      />

      {docsQuery.isError ? <BackendNotice onRetry={() => void docsQuery.refetch()} /> : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <DocumentPreview document={activeDoc} anchorLabel={anchorLabel} />
        <EvidencePanel
          metrics={metricsQuery.data ?? []}
          onFocusAnchor={(anchor) => setAnchorLabel(anchor)}
        />
      </div>
    </div>
  );
}
