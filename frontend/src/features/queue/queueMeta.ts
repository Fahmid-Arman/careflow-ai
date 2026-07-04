import type { BadgeTone } from '../../components/ui/Badge'

/** Queue auto-refresh cadence (ms). Exported so tests can assert the cadence. */
export const QUEUE_REFRESH_MS = 15_000

/** Selectable queue states, mirroring the backend QueueEntry.State choices. */
export const QUEUE_STATE_OPTIONS: Array<{ value: string; label: string }> = [
  { value: 'QUEUED', label: 'Queued' },
  { value: 'CALLED', label: 'Called' },
  { value: 'IN_SERVICE', label: 'In service' },
  { value: 'DONE', label: 'Done' },
  { value: 'SKIPPED', label: 'Skipped' },
  { value: 'CANCELLED', label: 'Cancelled' },
]

const STATE_LABELS: Record<string, string> = Object.fromEntries(
  QUEUE_STATE_OPTIONS.map((option) => [option.value, option.label]),
)

export function queueStateLabel(state: string): string {
  return STATE_LABELS[state] ?? state
}

export function queueStateTone(state: string): BadgeTone {
  switch (state) {
    case 'IN_SERVICE':
    case 'DONE':
      return 'sage'
    case 'CALLED':
      return 'amber'
    default:
      return 'neutral'
  }
}

/** Tier is binary in the backend: 0 = emergency, everything else = standard. */
export function tierLabel(tier: number): string {
  return tier === 0 ? 'Emergency' : 'Standard'
}

export function tierTone(tier: number): BadgeTone {
  return tier === 0 ? 'terracotta' : 'sage'
}
