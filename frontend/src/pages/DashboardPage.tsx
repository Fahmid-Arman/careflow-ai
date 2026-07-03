import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { StatCard } from '../components/ui/StatCard'

export function DashboardPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-2xl font-semibold text-ink">Dashboard</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Today's clinic operations at a glance.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Visits today" value="—" hint="Coming in the next phase" />
        <StatCard label="Waiting now" value="—" accent="terracotta" />
        <StatCard label="Avg. estimated wait" value="—" accent="sage" />
        <StatCard label="Override rate" value="—" accent="amber" />
      </div>

      <Card
        title="Clinic KPI dashboard"
        subtitle="Service-lane load, department capacity, flow-step progress, and override activity."
      >
        <EmptyState
          title="KPI widgets arrive in the dashboard phase"
          hint="This page will read live operational stats from /api/v1/dashboard/stats/."
        />
      </Card>
    </div>
  )
}
