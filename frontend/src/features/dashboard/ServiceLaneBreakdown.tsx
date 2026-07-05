import { EmptyState } from '../../components/ui/EmptyState'
import type { DashboardStats } from '../../api/types'

const EMERGENCY_LANE_CODE = 'EMERGENCY_ATTENTION'

/** Horizontal CSS bars showing active load per service lane. */
export function ServiceLaneBreakdown({
  lanes,
}: {
  lanes: DashboardStats['by_service_lane']
}) {
  if (lanes.length === 0) {
    return (
      <EmptyState
        title="No lane activity recorded for today"
        hint="Active service-lane movement will appear here as visits are processed."
      />
    )
  }

  const maxActive = Math.max(...lanes.map((lane) => lane.active_visits), 1)

  return (
    <ul className="space-y-4">
      {lanes.map((lane) => {
        const isEmergency = lane.code === EMERGENCY_LANE_CODE
        const width = Math.round((lane.active_visits / maxActive) * 100)
        return (
          <li key={lane.service_lane_id} className="space-y-1.5">
            <div className="flex items-baseline justify-between gap-3">
              <span
                className={`text-sm font-medium ${
                  isEmergency ? 'text-terracotta-hover' : 'text-ink'
                }`}
              >
                {lane.name}
              </span>
              <span className="text-xs text-ink-muted">
                <span className="stat-number font-serif text-sm text-ink">
                  {lane.active_visits}
                </span>{' '}
                active · {lane.waiting_visits} waiting
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-sand">
              <div
                className={`h-full rounded-full ${
                  isEmergency ? 'bg-terracotta' : 'bg-sage'
                }`}
                style={{ width: `${width}%` }}
              />
            </div>
          </li>
        )
      })}
    </ul>
  )
}
