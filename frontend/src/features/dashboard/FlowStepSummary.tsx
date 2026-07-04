import type { DashboardStats } from '../../api/types'

const STEP_LABELS: Array<{
  key: keyof DashboardStats['flow_steps']
  label: string
  accent: string
}> = [
  { key: 'pending', label: 'Pending', accent: 'text-ink' },
  { key: 'in_progress', label: 'In progress', accent: 'text-amber' },
  { key: 'done', label: 'Done', accent: 'text-sage-deep' },
  { key: 'skipped', label: 'Skipped', accent: 'text-ink-muted' },
  { key: 'cancelled', label: 'Cancelled', accent: 'text-clay' },
]

/** Diagnostic flow-step counts by status for today's visits. */
export function FlowStepSummary({
  flowSteps,
}: {
  flowSteps: DashboardStats['flow_steps']
}) {
  return (
    <div className="grid grid-cols-3 gap-3 sm:grid-cols-5">
      {STEP_LABELS.map(({ key, label, accent }) => (
        <div
          key={key}
          className="rounded-lg border border-border bg-elevated px-3 py-3 text-center"
        >
          <p className={`stat-number font-serif text-2xl font-medium ${accent}`}>
            {flowSteps[key]}
          </p>
          <p className="mt-1 text-xs text-ink-muted">{label}</p>
        </div>
      ))}
    </div>
  )
}
