import { Badge } from '../../components/ui/Badge'
import { formatDateTime } from '../../lib/format'
import { OverrideTypeBadge } from './OverrideTypeBadge'
import { decisionTypeLabel } from './overrideMeta'
import type { StaffOverride } from '../../api/types'

function Snapshot({ label, data }: { label: string; data: Record<string, unknown> }) {
  const entries = Object.entries(data)
  if (entries.length === 0) return null
  return (
    <div>
      <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
        {label}
      </p>
      <dl className="mt-0.5 space-y-0.5">
        {entries.map(([key, value]) => (
          <div key={key} className="flex justify-between gap-2 text-xs">
            <dt className="text-ink-muted">{key.replace(/_/g, ' ')}</dt>
            <dd className="text-ink">{String(value)}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

export function OverrideCard({ override }: { override: StaffOverride }) {
  return (
    <div className="space-y-3 rounded-lg border border-border bg-elevated px-4 py-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <OverrideTypeBadge type={override.override_type} />
          <Badge tone="neutral">{decisionTypeLabel(override.decision_type)}</Badge>
          {override.applied ? (
            <Badge tone="sage">Applied</Badge>
          ) : (
            <Badge tone="neutral">Not applied</Badge>
          )}
        </div>
        <span className="text-xs text-ink-faint">
          {formatDateTime(override.created_at)}
        </span>
      </div>

      <p className="text-sm text-ink">{override.reason}</p>

      <div className="grid gap-3 sm:grid-cols-2">
        <Snapshot label="System recommendation" data={override.system_recommendation} />
        <Snapshot label="Staff decision" data={override.staff_decision} />
      </div>

      <p className="text-xs text-ink-faint">
        Recorded by {override.staff?.username ?? 'unknown'}
      </p>
    </div>
  )
}
