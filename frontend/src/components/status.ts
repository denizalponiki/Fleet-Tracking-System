import type { ChipTone } from './Chip';

/** Tone for the status values defined in docs/openapi.yaml. */
export function statusTone(status: string): ChipTone {
  switch (status) {
    case 'AVAILABLE':
    case 'OK':
    case 'COMPLETED':
      return 'success';
    case 'IN_USE':
    case 'CONFIRMED':
    case 'ACTIVE':
      return 'info';
    case 'IN_MAINTENANCE':
    case 'DUE_SOON':
      return 'warning';
    case 'DUE':
    case 'OVERDUE':
    case 'OPEN':
    case 'BLOCKED':
      return 'danger';
    default:
      return 'neutral';
  }
}
