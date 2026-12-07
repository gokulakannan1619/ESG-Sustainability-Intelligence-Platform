import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  BackendNotice,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  FilterDropdown,
  LoadingSkeleton,
  SearchInput,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useWorkspace } from '@/hooks/useWorkspace';
import { metricsEvidenceService } from '@/services/esgServices';

export function EvidenceExplorerPage() {
  const { selectedCompanyId, reportingYear } = useWorkspace();
  const [query, setQuery] = useState('');
  const [sourceType, setSourceType] = useState('');
  const [scopeFilter, setScopeFilter] = useState<'all' | 'company'>('all');

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['evidence-search', scopeFilter, selectedCompanyId, reportingYear, query, sourceType],
    queryFn: () =>
      metricsEvidenceService.searchEvidence({
        company_id: scopeFilter === 'company' ? selectedCompanyId : undefined,
        year: reportingYear,
        query: query || undefined,
        source_type: sourceType || undefined,
      }),
    enabled: scopeFilter === 'all' || Boolean(selectedCompanyId),
    retry: false,
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="08B. Hybrid RAG Evidence Explorer"
        description="Search persistent ChromaDB semantic vectors and BM25 keyword indices with duplicate-source detection."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          value={query}
          onChange={setQuery}
          placeholder="Semantic & keyword search across indexed evidence..."
          className="w-96"
        />
        <FilterDropdown
          ariaLabel="Filter company scope"
          value={scopeFilter}
          onChange={(val) => setScopeFilter(val === 'company' ? 'company' : 'all')}
          placeholder="All Companies"
          options={[
            { value: 'all', label: 'All Companies' },
            { value: 'company', label: 'Selected Company Only' },
          ]}
        />
        <FilterDropdown
          ariaLabel="Filter source type"
          value={sourceType}
          onChange={setSourceType}
          placeholder="All Source Types"
          options={[
            { value: 'document', label: 'Local Document' },
            { value: 'web', label: 'Permitted Web Source' },
            { value: 'calculation', label: 'Calculation Lineage' },
          ]}
        />
      </div>

      {isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : data.length === 0 ? (
        <EmptyState
          title="No Indexed Evidence Found"
          description="Process sustainability documents or web disclosures through RAGAgent to query grounded chunks."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {data.map((ev) => (
            <Card key={ev.id}>
              <CardHeader
                title={ev.document_name}
                subtitle={`${ev.company_name ? `${ev.company_name} · ` : ''}FY ${ev.reporting_year} · ${ev.facility_name ?? 'Corporate'}`}
                action={
                  <StatusBadge
                    label={ev.is_primary ? 'Primary' : 'Duplicate'}
                    tone={ev.is_primary ? 'teal' : 'warning'}
                  />
                }
              />
              <CardBody className="space-y-3">
                <p className="text-xs text-text-secondary leading-relaxed">{ev.excerpt}</p>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-text-secondary">
                    {ev.page_number != null ? `Page ${ev.page_number}` : ev.excel_sheet ?? ev.source_type}
                  </span>
                  <Link
                    to={`/evidence-viewer?doc=${encodeURIComponent(ev.document_id)}`}
                    className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                  >
                    Inspect Source <ExternalLink className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
