import type { BadgeTone } from '../../components/ui/Badge'
import type { UrgencyHint, VisitStatus, VisitType } from '../../api/types'

export const VISIT_STATUS_OPTIONS: Array<{ value: VisitStatus; label: string }> = [
  { value: 'REGISTERED', label: 'Registered' },
  { value: 'WAITING', label: 'Waiting' },
  { value: 'CALLED', label: 'Called' },
  { value: 'IN_SERVICE', label: 'In service' },
  { value: 'IN_DIAGNOSTIC', label: 'In diagnostic' },
  { value: 'COMPLETED', label: 'Completed' },
  { value: 'CANCELLED', label: 'Cancelled' },
]

export const VISIT_TYPE_OPTIONS: Array<{ value: VisitType; label: string }> = [
  { value: 'WALK_IN', label: 'Walk-in' },
  { value: 'APPOINTMENT', label: 'Appointment' },
]

export const URGENCY_OPTIONS: Array<{ value: UrgencyHint; label: string }> = [
  { value: 'UNKNOWN', label: 'Unknown' },
  { value: 'LOW', label: 'Low' },
  { value: 'MEDIUM', label: 'Medium' },
  { value: 'HIGH', label: 'High' },
  { value: 'CRITICAL', label: 'Critical' },
]

const STATUS_LABELS: Record<string, string> = Object.fromEntries(
  VISIT_STATUS_OPTIONS.map((option) => [option.value, option.label]),
)
const TYPE_LABELS: Record<string, string> = Object.fromEntries(
  VISIT_TYPE_OPTIONS.map((option) => [option.value, option.label]),
)
const URGENCY_LABELS: Record<string, string> = Object.fromEntries(
  URGENCY_OPTIONS.map((option) => [option.value, option.label]),
)

export function visitStatusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status
}

export function visitTypeLabel(type: string): string {
  return TYPE_LABELS[type] ?? type
}

export function urgencyLabel(urgency: string): string {
  return URGENCY_LABELS[urgency] ?? urgency
}

export function visitStatusTone(status: string): BadgeTone {
  switch (status) {
    case 'WAITING':
      return 'amber'
    case 'CALLED':
    case 'IN_SERVICE':
    case 'IN_DIAGNOSTIC':
    case 'COMPLETED':
      return 'sage'
    default:
      return 'neutral'
  }
}

export function urgencyTone(urgency: string): BadgeTone {
  switch (urgency) {
    case 'CRITICAL':
      return 'terracotta'
    case 'HIGH':
      return 'clay'
    case 'MEDIUM':
      return 'amber'
    case 'LOW':
      return 'sage'
    default:
      return 'neutral'
  }
}
