import { useEffect, useState } from 'react';
import { Download, FileText } from 'lucide-react';
import { Button, Card, CardBody, CardHeader, EmptyState, StatusBadge } from '@/components/common';
import { apiClient } from '@/services/apiClient';
import type { ESGDocument } from '@/types/esg';

interface DocumentPreviewProps {
  document: ESGDocument | null;
  anchorLabel?: string;
}

export function DocumentPreview({ document, anchorLabel }: DocumentPreviewProps) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewMime, setPreviewMime] = useState<string>('');
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  useEffect(() => {
    if (!document) {
      setPreviewUrl(null);
      setPreviewMime('');
      setPreviewError(null);
      return;
    }

    if (document.status === 'failed' && document.error_message) {
      setPreviewUrl(null);
      setPreviewMime('');
      setLoadingPreview(false);
      setPreviewError(document.error_message);
      return;
    }

    let cancelled = false;
    let objectUrl: string | null = null;
    setLoadingPreview(true);
    setPreviewError(null);

    apiClient
      .get<Blob>(`/documents/${document.id}/file?inline=1`, { responseType: 'blob' })
      .then((res) => {
        if (cancelled) return;
        const blob = res.data;
        objectUrl = URL.createObjectURL(blob);
        setPreviewUrl(objectUrl);
        const inferredMime = document.filename.toLowerCase().endsWith('.pdf')
          ? 'application/pdf'
          : '';
        setPreviewMime(blob.type || inferredMime);
      })
      .catch(() => {
        if (!cancelled) {
          setPreviewUrl(null);
          setPreviewError('Unable to stream document preview from backend storage.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingPreview(false);
      });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [document]);

  const handleDownload = async () => {
    if (!document) return;
    const res = await apiClient.get<Blob>(`/documents/${document.id}/file`, {
      responseType: 'blob',
    });
    const url = URL.createObjectURL(res.data);
    const link = window.document.createElement('a');
    link.href = url;
    link.download = document.filename;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <Card className="h-full">
      <CardHeader
        title={document ? document.filename : 'Original Document Viewer'}
        subtitle={
          document
            ? `${document.document_type} · FY ${document.reporting_year}${anchorLabel ? ` · Anchor: ${anchorLabel}` : ''}`
            : 'Select an uploaded document to inspect its original source and metadata'
        }
        action={
          document ? (
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => void handleDownload()}>
                <Download className="h-3.5 w-3.5" />
                Download
              </Button>
              <StatusBadge label={document.status} />
            </div>
          ) : undefined
        }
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
            {loadingPreview ? (
              <div className="flex min-h-[360px] items-center justify-center rounded-lg border border-border bg-slate-50 text-xs text-text-secondary">
                Loading document preview...
              </div>
            ) : previewError ? (
              <div className="flex min-h-[360px] items-center justify-center rounded-lg border border-dashed border-border bg-slate-50 p-6 text-center text-xs text-text-secondary">
                {previewError}
              </div>
            ) : previewUrl && previewMime.includes('pdf') ? (
              <iframe
                title={document.filename}
                src={previewUrl}
                className="h-[420px] w-full rounded-lg border border-border bg-white"
              />
            ) : previewUrl && previewMime.startsWith('image/') ? (
              <img
                src={previewUrl}
                alt={document.filename}
                className="max-h-[420px] w-full rounded-lg border border-border object-contain bg-white"
              />
            ) : (
              <div className="flex min-h-[320px] flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border bg-slate-50 p-6 text-center text-xs text-text-secondary">
                <p>Inline preview is available for PDF and image files. Use Download above to open {document.filename}.</p>
              </div>
            )}
          </div>
        )}
      </CardBody>
    </Card>
  );
}
