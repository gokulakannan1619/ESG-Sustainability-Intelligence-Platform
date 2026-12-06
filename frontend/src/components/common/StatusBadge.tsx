import type { StatusTone } from '@/types/common';
import { cn } from '@/utils/cn';
import { resolveStatusTone } from '@/utils/status';

interface StatusBadgeProps {
  label: string;
  tone?: StatusTone;
  dot?: boolean;
  className?: string;
}

const TONE_MAP: Record<StatusTone, { wrapper: string; dot: string }> = {
  success: {
    wrapper: 'bg-success-light text-green-800 border-green-200',
    dot: 'bg-success',
  },
  warning: {
    wrapper: 'bg-warning-light text-amber-800 border-amber-200',
    dot: 'bg-warning',
  },
  danger: {
    wrapper: 'bg-danger-light text-red-800 border-red-200',
    dot: 'bg-danger',
  },
  info: {
    wrapper: 'bg-secondary-light text-blue-800 border-blue-200',
    dot: 'bg-secondary',
  },
  teal: {
    wrapper: 'bg-primary-light text-teal-900 border-teal-200',
    dot: 'bg-primary',
  },
  neutral: {
    wrapper: 'bg-slate-100 text-slate-700 border-slate-200',
    dot: 'bg-text-secondary',
  },
};

export function StatusBadge({ label, tone, dot = true, className }: StatusBadgeProps) {
  const effectiveTone = tone ?? resolveStatusTone(label);
  const styles = TONE_MAP[effectiveTone];

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap',
        styles.wrapper,
        className
      )}
    >
      {dot ? <span className={cn('h-1.5 w-1.5 rounded-full', styles.dot)} /> : null}
      {label}
    </span>
  );
}
