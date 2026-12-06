import { useState } from 'react';
import { Save } from 'lucide-react';
import { Button, Card, CardBody, CardHeader, StatusBadge } from '@/components/common';
import type { QuestionAnswerItem } from '@/types/esg';

interface AnswerEditorProps {
  item: QuestionAnswerItem;
  onSaveEdit: (answerId: string, text: string) => void;
  isSaving?: boolean;
}

export function AnswerEditor({ item, onSaveEdit, isSaving = false }: AnswerEditorProps) {
  const [draft, setDraft] = useState(item.answer_text);

  return (
    <Card className="h-full">
      <CardHeader
        title="AI Grounded Answer"
        subtitle={`Period: ${item.reporting_period} · Verification: ${item.verification_status}`}
        action={<StatusBadge label={item.status} />}
      />
      <CardBody className="space-y-4">
        <div className="rounded-lg bg-workspace/70 p-3 text-xs text-text-secondary">
          Model confidence alone does not verify an answer. Verify evidence citations and
          calculations before approval.
        </div>

        <textarea
          aria-label="Answer text editor"
          rows={8}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="No grounded answer generated yet..."
          className="w-full rounded-lg border border-border bg-card p-3 text-sm text-text-main focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
        />

        {item.rejection_reason ? (
          <div className="rounded-lg border border-red-200 bg-danger-light/40 p-3 text-xs text-danger">
            <strong>Rejection Reason:</strong> {item.rejection_reason}
          </div>
        ) : null}

        <div className="flex items-center justify-between">
          <span className="text-xs text-text-secondary">
            Confidence:{' '}
            {item.confidence !== null ? `${(item.confidence * 100).toFixed(0)}%` : 'Not scored'}
          </span>
          <Button
            size="sm"
            variant="outline"
            loading={isSaving}
            icon={<Save className="h-3.5 w-3.5" />}
            onClick={() => onSaveEdit(item.id, draft)}
          >
            Save Edit
          </Button>
        </div>
      </CardBody>
    </Card>
  );
}
