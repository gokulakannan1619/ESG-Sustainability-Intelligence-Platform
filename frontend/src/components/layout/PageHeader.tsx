import type { ReactNode } from 'react';
import { StatusBadge } from '@/components/common/StatusBadge';
import type { StatusTone } from '@/types/common';

interface PageHeaderProps {
  title: string;
  description?: string;
  badge?: { label: string; tone?: StatusTone };
  actions?: ReactNode;
}

export function PageHeader({ title, description, badge, actions }: PageHeaderProps) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl font-semibold tracking-tight text-text-main">{title}</h1>
          {badge ? <StatusBadge label={badge.label} tone={badge.tone} /> : null}
        </div>
        {description ? <p className="mt-1 text-sm text-text-secondary">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2.5">{actions}</div> : null}
    </div>
  );
}
