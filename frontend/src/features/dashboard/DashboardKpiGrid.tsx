import { StatCard } from '../../components/ui/StatCard'
import { formatMinutes, formatPercent } from '../../lib/format'
import type { DashboardStats } from '../../api/types'

/** Top-line operational KPI cards derived from the dashboard summary. */
export function DashboardKpiGrid({ summary }: { summary: DashboardStats['summary'] }) {
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
      <StatCard
        label="Visits today"
        value={summary.visits_today}
        hint={`${summary.active_visits} active now`}
      />
      <StatCard
        label="Currently waiting"
        value={summary.waiting_visits}
        accent="amber"
        hint={`${summary.active_queue_entries} in queue`}
      />
      <StatCard
        label="Emergency waiting"
        value={summary.emergency_waiting}
        accent="terracotta"
        hint="Emergency lane, tier 0"
      />
      <StatCard
        label="Avg. estimated wait"
        value={formatMinutes(summary.average_estimated_wait_minutes)}
        accent="sage"
        hint={`Total path ${formatMinutes(summary.average_total_estimated_minutes)}`}
      />
      <StatCard
        label="In service"
        value={summary.in_service_visits}
        hint={`${summary.completed_visits} completed`}
      />
      <StatCard
        label="Override rate"
        value={formatPercent(summary.override_rate_percent)}
        accent="amber"
        hint="Accountability signal"
      />
    </div>
  )
}
