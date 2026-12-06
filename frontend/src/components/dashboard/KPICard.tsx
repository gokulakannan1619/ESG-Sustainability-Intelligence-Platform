import type { LucideIcon } from 'lucide-react';
import { Card } from '@/components/common';
import { cn } from '@/utils/cn';

interface KPICardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: LucideIcon;
  tone?: 'teal' | 'blue' | 'success' | 'warning' | 'danger' | 'neutral';
}

const ICON_TONES = {
  teal: 'bg-primary-light text-primary',
  blue: 'bg-secondary-light text-secondary',
  success: 'bg-success-light text-success',
  warning: 'bg-warning-light text-warning',
  danger: 'bg-danger-light text-danger',
  neutral: 'bg-slate-100 text-text-secondary',
};

export function KPICard({
  title,
  value,
  subtitle,
  icon: Icon,
  tone = 'teal',
}: KPICardProps) {
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium text-text-secondary truncate">{title}</p>
          <p className="mt-1.5 text-2xl font-semibold tracking-tight text-text-main">{value}</p>
          {subtitle ? <p className="mt-1 text-xs text-text-secondary truncate">{subtitle}</p> : null}
        </div>
        <div
          className={cn(
            'flex h-9 w-9 shrink-0 items-center justify-center rounded-lg',
            ICON_TONES[tone]
          )}
        >
          <Icon className="h-4 w-4" />
        </div>
      </div>
    </Card>
  );
}
