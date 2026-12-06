import type { StatusTone } from '@/types/common';

const AUTO_STATUS_TONES: Record<string, StatusTone> = {
  approved: 'success',
  verified: 'success',
  completed: 'success',
  disclosed: 'success',
  active: 'success',
  registered: 'teal',
  answered: 'teal',
  running: 'info',
  processing: 'info',
  'in progress': 'info',
  'partially answered': 'warning',
  'partially disclosed': 'warning',
  'pending review': 'warning',
  'requires review': 'warning',
  'missing information': 'warning',
  'conflict detected': 'danger',
  rejected: 'danger',
  failed: 'danger',
  error: 'danger',
  'potential non-compliance': 'danger',
  'not found': 'neutral',
  'not started': 'neutral',
  'not applicable': 'neutral',
  idle: 'neutral',
};

export function resolveStatusTone(label: string): StatusTone {
  return AUTO_STATUS_TONES[label.trim().toLowerCase()] ?? 'neutral';
}
