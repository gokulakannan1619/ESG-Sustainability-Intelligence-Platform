import type { SelectOption } from '@/types/common';
import { cn } from '@/utils/cn';

interface FilterDropdownProps {
  label?: string;
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  placeholder?: string;
  className?: string;
  ariaLabel?: string;
}

export function FilterDropdown({
  label,
  value,
  onChange,
  options,
  placeholder = 'All',
  className,
  ariaLabel,
}: FilterDropdownProps) {
  return (
    <div className={cn('flex items-center gap-2', className)}>
      {label ? (
        <span className="text-xs font-medium text-text-secondary whitespace-nowrap">{label}</span>
      ) : null}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-label={ariaLabel ?? label ?? 'Filter'}
        className="h-9 rounded-lg border border-border bg-card px-3 text-sm text-text-main focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
      >
        <option value="">{placeholder}</option>
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
}
