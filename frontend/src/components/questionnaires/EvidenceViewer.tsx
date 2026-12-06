import { ExternalLink, FileSearch } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Card, CardBody, CardHeader, EmptyState, StatusBadge } from '@/components/common';
import type { EvidenceRecord } from '@/types/esg';

interface EvidenceViewerProps {
  evidence: EvidenceRecord[];
}

export function EvidenceViewer({ evidence }: EvidenceViewerProps) {
  return (
    <Card className="h-full">
      <CardHeader
        title="Supporting Evidence"
        subtitle="Traceable citations from verified local documents or calculations"
      />
      <CardBody className="space-y-3">
        {evidence.length === 0 ? (
          <EmptyState
            icon={<FileSearch className="h-5 w-5" />}
            title="Missing Evidence"
            description="No supporting evidence found for this question. Missing evidence cannot be fabricated."
          />
        ) : (
          evidence.map((ev) => (
            <div key={ev.id} className="rounded-lg border border-border bg-workspace/50 p-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-text-main truncate">
                  {ev.document_name}
                </span>
                <StatusBadge
                  label={ev.is_primary ? 'Primary Source' : 'Duplicate Ref'}
                  tone={ev.is_primary ? 'teal' : 'neutral'}
                />
              </div>
              <p className="text-xs text-text-secondary">{ev.excerpt}</p>
              <div className="flex items-center justify-between text-[11px] text-text-secondary">
                <span>
                  FY {ev.reporting_year}
                  {ev.page_number != null ? ` · Page ${ev.page_number}` : ''}
                  {ev.excel_sheet ? ` · ${ev.excel_sheet}!${ev.cell_ref ?? ''}` : ''}
                </span>
                <Link
                  to={`/evidence-viewer?doc=${encodeURIComponent(ev.document_id)}`}
                  className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                >
                  Open Source <ExternalLink className="h-3 w-3" />
                </Link>
              </div>
            </div>
          ))
        )}
      </CardBody>
    </Card>
  );
}
