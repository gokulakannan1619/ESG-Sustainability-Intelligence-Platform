import { Card, CardBody, StatusBadge } from '@/components/common';
import type { QuestionAnswerItem } from '@/types/esg';
import { cn } from '@/utils/cn';

interface QuestionCardProps {
  item: QuestionAnswerItem;
  selected?: boolean;
  onSelect: (item: QuestionAnswerItem) => void;
}

export function QuestionCard({ item, selected = false, onSelect }: QuestionCardProps) {
  return (
    <button
      type="button"
      onClick={() => onSelect(item)}
      className={cn(
        'w-full text-left transition-colors rounded-card',
        selected ? 'ring-2 ring-primary' : undefined
      )}
    >
      <Card className={cn('p-3.5', selected ? 'border-primary bg-primary-light/10' : undefined)}>
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-primary">{item.question_code}</span>
          <StatusBadge label={item.status} />
        </div>
        <p className="mt-1.5 text-sm font-medium text-text-main line-clamp-2">
          {item.question_text}
        </p>
        <CardBody className="p-0 pt-2 flex items-center justify-between text-xs text-text-secondary">
          <span>{item.category}</span>
          <span>{item.evidence.length} evidence ref(s)</span>
        </CardBody>
      </Card>
    </button>
  );
}
