import { Badge } from '../../components/ui/Badge'
import { formatClockTime } from '../../lib/format'
import {
  queueStateLabel,
  queueStateTone,
  tierLabel,
  tierTone,
} from './queueMeta'
import type { QueueItem } from '../../api/types'

interface QueueTableProps {
  items: QueueItem[]
  onRowClick: (visitId: number) => void
}

const HEADERS = [
  '#',
  'Visit',
  'Patient',
  'Department',
  'Service lane',
  'State',
  'Tier',
  'Score',
  'Enqueued',
]

export function QueueTable({ items, onRowClick }: QueueTableProps) {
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
          {items.map((item, index) => {
            const emergency = item.tier === 0
            return (
              <tr
                key={item.queue_entry}
                tabIndex={0}
                onClick={() => onRowClick(item.visit)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault()
                    onRowClick(item.visit)
                  }
                }}
                className={`cursor-pointer border-b border-border transition-colors last:border-b-0 hover:bg-parchment focus:bg-parchment focus:outline-none ${
                  emergency ? 'border-l-2 border-l-terracotta' : ''
                }`}
              >
                <td className="px-3 py-2 text-ink-faint">{index + 1}</td>
                <td className="px-3 py-2 font-medium text-ink">
                  {item.visit_code}
                </td>
                <td className="px-3 py-2 text-ink-muted">{item.patient_code}</td>
                <td className="px-3 py-2 text-ink-muted">
                  {item.department.name}
                </td>
                <td className="px-3 py-2 text-ink-muted">
                  {item.service_lane?.name ?? '—'}
                </td>
                <td className="px-3 py-2">
                  <Badge tone={queueStateTone(item.state)}>
                    {queueStateLabel(item.state)}
                  </Badge>
                </td>
                <td className="px-3 py-2">
                  <Badge tone={tierTone(item.tier)}>{tierLabel(item.tier)}</Badge>
                </td>
                <td className="px-3 py-2">
                  <span className="stat-number font-serif text-ink">
                    {item.priority_score}
                  </span>
                </td>
                <td className="px-3 py-2 text-ink-muted">
                  {formatClockTime(item.enqueued_at)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
