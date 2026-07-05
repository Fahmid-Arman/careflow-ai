import type { BadgeTone } from '../../components/ui/Badge'
import type { StepStatus } from '../../api/types'

export const STEP_STATUS_OPTIONS: Array<{ value: StepStatus; label: string }> = [
  { value: 'PENDING', label: 'Pending' },
  { value: 'IN_PROGRESS', label: 'In progress' },
  { value: 'DONE', label: 'Done' },
  { value: 'SKIPPED', label: 'Skipped' },
  { value: 'CANCELLED', label: 'Cancelled' },
]

export const STEP_TYPE_OPTIONS: Array<{ value: string; label: string }> = [
  { value: 'REGISTRATION', label: 'Registration' },
  { value: 'PAYMENT', label: 'Payment' },
  { value: 'SAMPLE_COLLECTION', label: 'Sample Collection' },
  { value: 'IMAGING', label: 'Imaging' },
  { value: 'REPORT_COLLECTION', label: 'Report Collection' },
  { value: 'DOCTOR_REVIEW', label: 'Doctor Review' },
  { value: 'DOCTOR_CONSULTATION', label: 'Doctor Consultation' },
  { value: 'PHARMACY', label: 'Pharmacy' },
  { value: 'ADMIN_BILLING', label: 'Admin/Billing' },
  { value: 'URGENT_REVIEW', label: 'Urgent Review' },
  { value: 'EMERGENCY_DESK', label: 'Emergency Desk' },
]

const STATUS_LABELS: Record<string, string> = Object.fromEntries(
  STEP_STATUS_OPTIONS.map((option) => [option.value, option.label]),
)
const TYPE_LABELS: Record<string, string> = Object.fromEntries(
  STEP_TYPE_OPTIONS.map((option) => [option.value, option.label]),
)

export function stepStatusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status
}

export function stepTypeLabel(type: string): string {
  return TYPE_LABELS[type] ?? type
}

export function stepStatusTone(status: string): BadgeTone {
  switch (status) {
    case 'IN_PROGRESS':
      return 'amber'
    case 'DONE':
      return 'sage'
    case 'CANCELLED':
      return 'clay'
    default:
      return 'neutral'
  }
}

/** Board columns, grouping terminal states into one lane. */
export const FLOW_COLUMNS: Array<{ key: string; label: string; statuses: StepStatus[] }> = [
  { key: 'PENDING', label: 'Pending', statuses: ['PENDING'] },
  { key: 'IN_PROGRESS', label: 'In progress', statuses: ['IN_PROGRESS'] },
  { key: 'DONE', label: 'Done', statuses: ['DONE'] },
  { key: 'CLOSED', label: 'Skipped / Cancelled', statuses: ['SKIPPED', 'CANCELLED'] },
]

/** Allowed status transitions, mirroring PriorityQueueService.ALLOWED_TRANSITIONS. */
const TRANSITIONS: Record<string, Array<{ status: StepStatus; label: string }>> = {
  PENDING: [
    { status: 'IN_PROGRESS', label: 'Start' },
    { status: 'SKIPPED', label: 'Skip' },
    { status: 'CANCELLED', label: 'Cancel' },
  ],
  IN_PROGRESS: [
    { status: 'DONE', label: 'Complete' },
    { status: 'CANCELLED', label: 'Cancel' },
  ],
  DONE: [],
  SKIPPED: [],
  CANCELLED: [],
}

export function stepTransitions(
  status: string,
): Array<{ status: StepStatus; label: string }> {
  return TRANSITIONS[status] ?? []
}
