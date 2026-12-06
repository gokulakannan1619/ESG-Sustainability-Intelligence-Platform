import { useRef, useState, type DragEvent } from 'react';
import { FileUp, UploadCloud } from 'lucide-react';
import { Button, Card, CardBody } from '@/components/common';
import { cn } from '@/utils/cn';

const ACCEPTED_EXTENSIONS = '.pdf,.xlsx,.xls,.docx,.doc,.png,.jpg,.jpeg,.tiff';

interface DocumentUploaderProps {
  onUpload: (files: File[], reportingYear: number) => void;
  defaultYear: number;
  isUploading?: boolean;
}

export function DocumentUploader({
  onUpload,
  defaultYear,
  isUploading = false,
}: DocumentUploaderProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [reportingYear, setReportingYear] = useState<number>(defaultYear);

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    const dropped = Array.from(e.dataTransfer.files);
    if (dropped.length > 0) setSelectedFiles(dropped);
  };

  const handleSubmit = () => {
    if (selectedFiles.length === 0) return;
    onUpload(selectedFiles, reportingYear);
    setSelectedFiles([]);
  };

  return (
    <Card>
      <CardBody className="space-y-4">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          className={cn(
            'flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-8 text-center transition-colors',
            dragActive ? 'border-primary bg-primary-light/20' : 'border-border bg-workspace/40'
          )}
        >
          <UploadCloud className="mb-2 h-8 w-8 text-primary" />
          <p className="text-sm font-semibold text-text-main">
            Drag and drop sustainability files here
          </p>
          <p className="mt-1 text-xs text-text-secondary">
            Supports Digital PDF, Scanned PDF (OCR), Excel (.xlsx/.xls), Word (.docx), and Images
          </p>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={ACCEPTED_EXTENSIONS}
            aria-label="Select sustainability documents"
            onChange={(e) => setSelectedFiles(Array.from(e.target.files ?? []))}
            className="hidden"
          />
          <Button
            variant="outline"
            size="sm"
            className="mt-4"
            onClick={() => inputRef.current?.click()}
            icon={<FileUp className="h-4 w-4" />}
          >
            Select Files
          </Button>
        </div>

        {selectedFiles.length > 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-workspace/60 px-4 py-3">
            <div className="text-xs text-text-main">
              <strong>{selectedFiles.length}</strong> file(s) staged:{' '}
              {selectedFiles.map((f) => f.name).join(', ')}
            </div>
            <div className="flex items-center gap-2">
              <label className="text-xs text-text-secondary">
                Year:
                <input
                  type="number"
                  value={reportingYear}
                  onChange={(e) => setReportingYear(Number(e.target.value))}
                  className="ml-1.5 h-8 w-20 rounded border border-border bg-card px-2 text-xs text-text-main"
                />
              </label>
              <Button size="sm" loading={isUploading} onClick={handleSubmit}>
                Upload & Extract
              </Button>
            </div>
          </div>
        ) : null}
      </CardBody>
    </Card>
  );
}
