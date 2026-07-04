import { Badge } from '../../components/ui/Badge'
import { EmptyState } from '../../components/ui/EmptyState'
import type { DashboardStats } from '../../api/types'

/** Active queue load per department with a capacity bar and overload badge. */
export function DepartmentLoadList({
  departments,
}: {
  departments: DashboardStats['by_department']
}) {
  if (departments.length === 0) {
    return (
      <EmptyState
        title="No active department load"
        hint="Departments appear here once visits are queued into them."
      />
    )
  }

  return (
    <ul className="space-y-3">
      {departments.map((dept) => {
        const width = Math.min(Math.round(dept.load_ratio * 100), 100)
        return (
          <li
            key={dept.department_id}
            className="rounded-lg border border-border bg-elevated px-4 py-3"
          >
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-sm font-medium text-ink">{dept.name}</p>
                <p className="text-xs text-ink-muted">
                  {dept.active_queue_entries} active · capacity{' '}
                  {dept.parallel_capacity}
                </p>
              </div>
              {dept.is_overloaded ? (
                <Badge tone="terracotta">Overloaded</Badge>
              ) : (
                <Badge tone="sage">Nominal</Badge>
              )}
            </div>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-sand">
              <div
                className={`h-full rounded-full ${
                  dept.is_overloaded ? 'bg-terracotta' : 'bg-sage'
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
