import { useCallback, useMemo, useState, type ReactNode } from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import { ToastContext, type ToastInput } from '@/contexts/contextStores';
import type { ToastMessage, ToastType } from '@/types/common';
import { cn } from '@/utils/cn';

const TOAST_STYLES: Record<ToastType, { border: string; iconColor: string; Icon: typeof Info }> = {
  success: { border: 'border-l-success', iconColor: 'text-success', Icon: CheckCircle2 },
  warning: { border: 'border-l-warning', iconColor: 'text-warning', Icon: AlertTriangle },
  error: { border: 'border-l-danger', iconColor: 'text-danger', Icon: XCircle },
  info: { border: 'border-l-secondary', iconColor: 'text-secondary', Icon: Info },
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const dismiss = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const notify = useCallback(
    (input: ToastInput) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      setToasts((prev) => [...prev, { id, ...input }]);
      window.setTimeout(() => {
        dismiss(id);
      }, 4500);
    },
    [dismiss]
  );

  const value = useMemo(() => ({ toasts, notify, dismiss }), [toasts, notify, dismiss]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        aria-label="Notifications"
        className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 pointer-events-none px-4 sm:px-0"
      >
        {toasts.map((toast) => {
          const { border, iconColor, Icon } = TOAST_STYLES[toast.type];
          return (
            <div
              key={toast.id}
              role="status"
              className={cn(
                'pointer-events-auto flex items-start gap-3 rounded-card border border-border border-l-4 bg-card p-3.5 shadow-lg',
                border
              )}
            >
              <Icon className={cn('mt-0.5 h-5 w-5 shrink-0', iconColor)} />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-text-main">{toast.title}</p>
                {toast.description ? (
                  <p className="mt-0.5 text-xs text-text-secondary">{toast.description}</p>
                ) : null}
              </div>
              <button
                type="button"
                aria-label="Dismiss notification"
                onClick={() => dismiss(toast.id)}
                className="rounded p-1 text-text-secondary hover:bg-workspace hover:text-text-main"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}
