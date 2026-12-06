export type StatusTone =
  | 'success'
  | 'warning'
  | 'danger'
  | 'info'
  | 'teal'
  | 'neutral';

export interface SelectOption {
  value: string;
  label: string;
}

export type ToastType = 'success' | 'warning' | 'error' | 'info';

export interface ToastMessage {
  id: string;
  type: ToastType;
  title: string;
  description?: string;
}
