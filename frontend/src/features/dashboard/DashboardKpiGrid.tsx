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
        hint="Registered today"
      />
      <StatCard
        label="Currently waiting"
        value={summary.active_queue_entries}
        accent="amber"
        hint="Active queue entries"
      />
      <StatCard
        label="Emergency waiting"
        value={summary.emergency_waiting}
        accent="terracotta"
        hint="Tier-0 attention required"
      />
      <StatCard
        label="Avg. estimated wait"
        value={formatMinutes(summary.average_estimated_wait_minutes)}
        accent="sage"
        hint="Based on latest estimates"
      />
      <StatCard
        label="In service"
        value={summary.in_service_visits}
        hint="Currently being served"
      />
      <StatCard
        label="Override rate"
        value={formatPercent(summary.override_rate_percent)}
        accent="amber"
        hint="Logged accountability signal"
      />
    </div>
  )
}
