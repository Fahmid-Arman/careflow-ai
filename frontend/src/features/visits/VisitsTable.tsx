import { Badge } from '../../components/ui/Badge'
import { formatClockTime } from '../../lib/format'
import { VisitStatusBadge } from './VisitStatusBadge'
import { urgencyLabel, urgencyTone, visitTypeLabel } from './visitMeta'
import type { VisitListItem } from '../../api/types'

interface VisitsTableProps {
  visits: VisitListItem[]
  onRowClick: (visitId: number) => void
}

const HEADERS = [
  'Visit',
  'Patient',
  'Status',
  'Type',
  'Urgency',
  'Risk',
  'Service lane',
  'Department',
  'Score',
  'Arrival',
]

export function VisitsTable({ visits, onRowClick }: VisitsTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr className="border-b border-border bg-sand/60 text-left">
            {HEADERS.map((header) => (
              <th
                key={header}
                className="px-3 py-2 text-xs font-semibold tracking-wide text-ink-muted uppercase"
              >
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {visits.map((visit) => (
            <tr
              key={visit.id}
              tabIndex={0}
              onClick={() => onRowClick(visit.id)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  onRowClick(visit.id)
                }
              }}
              className="cursor-pointer border-b border-border transition-colors last:border-b-0 hover:bg-parchment focus:bg-parchment focus:outline-none"
            >
              <td className="px-3 py-2 font-medium text-ink">{visit.visit_code}</td>
              <td className="px-3 py-2 text-ink-muted">
                <span className="text-ink">{visit.patient.full_name}</span>
                <span className="block text-xs text-ink-faint">
                  {visit.patient.patient_code}
                </span>
              </td>
              <td className="px-3 py-2">
                <VisitStatusBadge status={visit.status} />
              </td>
              <td className="px-3 py-2 text-ink-muted">
                {visitTypeLabel(visit.visit_type)}
              </td>
              <td className="px-3 py-2">
                <Badge tone={urgencyTone(visit.urgency_hint)}>
                  {urgencyLabel(visit.urgency_hint)}
                </Badge>
              </td>
              <td className="px-3 py-2">
                {visit.risk_flag ? (
                  <Badge tone="terracotta">Risk</Badge>
                ) : (
                  <span className="text-ink-faint">—</span>
                )}
              </td>
              <td className="px-3 py-2 text-ink-muted">
                {visit.service_lane?.name ?? '—'}
              </td>
              <td className="px-3 py-2 text-ink-muted">
                {visit.department?.name ?? '—'}
              </td>
              <td className="px-3 py-2">
                <span className="stat-number font-serif text-ink">
                  {visit.priority_score}
                </span>
              </td>
              <td className="px-3 py-2 text-ink-muted">
                {formatClockTime(visit.arrival_time)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
