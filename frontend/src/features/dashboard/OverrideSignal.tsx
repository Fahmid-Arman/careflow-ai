import { formatPercent } from '../../lib/format'
import type { DashboardStats } from '../../api/types'

/** Override activity summary with an accountability note. */
export function OverrideSignal({
  overrides,
}: {
  overrides: DashboardStats['overrides']
}) {
  const stats: Array<{ label: string; value: string | number }> = [
    { label: 'Decisions', value: overrides.total_decisions },
    { label: 'Accepted', value: overrides.accepted },
    { label: 'Overridden', value: overrides.overridden },
    { label: 'Override rate', value: formatPercent(overrides.override_rate_percent) },
  ]

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {stats.map((stat) => (
          <div key={stat.label}>
            <p className="stat-number font-serif text-2xl font-medium text-ink">
              {stat.value}
            </p>
            <p className="mt-0.5 text-xs text-ink-muted">{stat.label}</p>
          </div>
        ))}
      </div>
      <p className="rounded-lg border border-border bg-parchment/60 px-3 py-2 text-xs text-ink-muted">
        Overrides are logged for operational accountability.
      </p>
    </div>
  )
}
