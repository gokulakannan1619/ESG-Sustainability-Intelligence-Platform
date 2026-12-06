import { FileText } from 'lucide-react';
import { Card, CardBody, CardHeader, EmptyState, StatusBadge } from '@/components/common';
import type { ESGDocument } from '@/types/esg';

interface DocumentPreviewProps {
  document: ESGDocument | null;
  anchorLabel?: string;
}

export function DocumentPreview({ document, anchorLabel }: DocumentPreviewProps) {
  return (
    <Card className="h-full">
      <CardHeader
        title={document ? document.filename : 'Original Document Viewer'}
        subtitle={
          document
            ? `${document.document_type} · FY ${document.reporting_year}${anchorLabel ? ` · Anchor: ${anchorLabel}` : ''}`
            : 'Select an uploaded document to inspect its original source and metadata'
        }
        action={document ? <StatusBadge label={document.status} /> : undefined}
      />
      <CardBody>
        {!document ? (
          <EmptyState
            icon={<FileText className="h-6 w-6" />}
            title="No Document Selected"
            description="Choose a document from the Document Intelligence Center or select an evidence reference to jump to its source anchor."
          />
        ) : (
          <div className="space-y-3">
            <div className="rounded-lg border border-border bg-workspace p-4 text-xs text-text-secondary">
              <p>
                <strong className="text-text-main">Document ID:</strong> {document.id}
              </p>
              <p className="mt-1">
                <strong className="text-text-main">Uploaded:</strong> {document.uploaded_at}
              </p>
              {anchorLabel ? (
                <p className="mt-1 text-primary font-medium">
                  Focused Source Anchor: {anchorLabel}
                </p>
              ) : null}
            </div>
            <div className="flex min-h-[320px] items-center justify-center rounded-lg border border-dashed border-border bg-slate-50 p-6 text-center text-xs text-text-secondary">
              Document binary/page preview renders here from local Flask file streaming (`/api/v1/documents/{document.id}/file`) once Phase 7 storage is connected.
            </div>
          </div>
        )}
      </CardBody>
    </Card>
  );
}
