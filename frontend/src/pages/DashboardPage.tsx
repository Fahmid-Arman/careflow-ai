import { useQuery } from '@tanstack/react-query'

import { normalizeApiError } from '../api/client'
import { getDashboardStats } from '../api/dashboard'
import { Card } from '../components/ui/Card'
import { InlineError } from '../components/ui/InlineError'
import { RefreshButton } from '../components/ui/RefreshButton'
import { SkeletonBlock } from '../components/ui/SkeletonBlock'
import { DashboardKpiGrid } from '../features/dashboard/DashboardKpiGrid'
import { DepartmentLoadList } from '../features/dashboard/DepartmentLoadList'
import { FlowStepSummary } from '../features/dashboard/FlowStepSummary'
import { OverrideSignal } from '../features/dashboard/OverrideSignal'
import { ServiceLaneBreakdown } from '../features/dashboard/ServiceLaneBreakdown'
import { formatUpdatedAt } from '../lib/format'

export function DashboardPage() {
  const { data, isLoading, isError, error, refetch, isFetching, dataUpdatedAt } =
    useQuery({
      queryKey: ['dashboard-stats'],
      queryFn: () => getDashboardStats(),
    })

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-ink">
            Operations Dashboard
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Live operational view of synthetic OPD visits, queue pressure, and
            diagnostic flow.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {data && (
            <span className="text-xs text-ink-faint">
              {formatUpdatedAt(dataUpdatedAt)}
            </span>
          )}
          <RefreshButton onClick={() => void refetch()} isFetching={isFetching} />
        </div>
      </header>

      {isLoading ? (
        <DashboardSkeleton />
      ) : isError ? (
        <DashboardError error={error} onRetry={() => void refetch()} />
      ) : data ? (
        <div className="space-y-6">
          <DashboardKpiGrid summary={data.summary} />

          <div className="grid gap-6 lg:grid-cols-2">
            <Card
              title="Service-lane load"
              subtitle="Active and waiting visits per operational lane."
            >
              <ServiceLaneBreakdown lanes={data.by_service_lane} />
            </Card>
            <Card
              title="Department load"
              subtitle="Active queue entries against parallel capacity."
            >
              <DepartmentLoadList departments={data.by_department} />
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card
              title="Diagnostic flow steps"
              subtitle="Today’s flow-plan steps by status."
            >
              <FlowStepSummary flowSteps={data.flow_steps} />
            </Card>
            <Card
              title="Override activity"
              subtitle="Accept and override decisions logged today."
            >
              <OverrideSignal overrides={data.overrides} />
            </Card>
          </div>
        </div>
      ) : null}
    </div>
  )
}

function DashboardSkeleton() {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, index) => (
          <SkeletonBlock key={index} className="h-24" />
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <SkeletonBlock className="h-56" />
        <SkeletonBlock className="h-56" />
      </div>
    </div>
  )
}

function DashboardError({
  error,
  onRetry,
}: {
  error: unknown
  onRetry: () => void
}) {
  const apiError = normalizeApiError(error)
  const restricted = apiError.status === 403

  return (
    <Card>
      <InlineError
        variant={restricted ? 'restricted' : 'error'}
        message={
          restricted
            ? 'Your role does not have access to the operations dashboard.'
            : apiError.message
        }
        onRetry={restricted ? undefined : onRetry}
      />
    </Card>
  )
}
