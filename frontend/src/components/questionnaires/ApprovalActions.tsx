import { useState } from 'react';
import { AlertTriangle, Calculator, CheckCircle2, RefreshCw, XCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/common';
import type { QuestionAnswerItem } from '@/types/esg';

interface ApprovalActionsProps {
  item: QuestionAnswerItem;
  onApprove: (answerId: string) => void;
  onReject: (answerId: string, reason: string) => void;
  onReevaluate: (answerId: string) => void;
}

export function ApprovalActions({
  item,
  onApprove,
  onReject,
  onReevaluate,
}: ApprovalActionsProps) {
  const [rejectOpen, setRejectOpen] = useState(false);
  const [reason, setReason] = useState('');

  const handleRejectSubmit = () => {
    if (!reason.trim()) return;
    onReject(item.id, reason.trim());
    setReason('');
    setRejectOpen(false);
  };

  const hasAnswerValue = Boolean(item.answer_text && item.answer_text.trim().length > 0);

  return (
    <div className="space-y-3">
      {!hasAnswerValue ? (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          No answer value yet. Enter a value above and save before approving.
        </p>
      ) : null}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          variant="primary"
          disabled={!hasAnswerValue}
          icon={<CheckCircle2 className="h-4 w-4" />}
          onClick={() => onApprove(item.id)}
        >
          Approve
        </Button>
        <Button
          size="sm"
          variant="danger"
          icon={<XCircle className="h-4 w-4" />}
          onClick={() => setRejectOpen((prev) => !prev)}
        >
          Reject
        </Button>
        <Button
          size="sm"
          variant="outline"
          icon={<RefreshCw className="h-4 w-4" />}
          onClick={() => onReevaluate(item.id)}
        >
          Request Re-evaluation
        </Button>
        {item.calculation_id ? (
          <Link to="/carbon-calculator">
            <Button size="sm" variant="ghost" icon={<Calculator className="h-4 w-4" />}>
              View Calculation
            </Button>
          </Link>
        ) : null}
        {item.has_conflict ? (
          <Link to="/conflicts">
            <Button size="sm" variant="ghost" icon={<AlertTriangle className="h-4 w-4 text-warning" />}>
              View Conflicts
            </Button>
          </Link>
        ) : null}
      </div>

      {rejectOpen ? (
        <div className="rounded-lg border border-red-200 bg-danger-light/30 p-3 space-y-2">
          <label className="block text-xs font-semibold text-text-main">
            Mandatory Rejection Reason
          </label>
          <textarea
            rows={2}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Explain why this answer is rejected (e.g., wrong unit or boundary)..."
            className="w-full rounded border border-border bg-card p-2 text-xs text-text-main"
          />
          <div className="flex justify-end gap-2">
            <Button size="sm" variant="outline" onClick={() => setRejectOpen(false)}>
              Cancel
            </Button>
            <Button
              size="sm"
              variant="danger"
              disabled={!reason.trim()}
              onClick={handleRejectSubmit}
            >
              Confirm Rejection
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
