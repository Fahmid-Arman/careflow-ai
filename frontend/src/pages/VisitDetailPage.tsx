import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'

import { normalizeApiError } from '../api/client'
import { getVisit } from '../api/visits'
import { useAuth } from '../auth/useAuth'
import { AccessRestricted } from '../components/layout/AccessRestricted'
import { Card } from '../components/ui/Card'
import { InlineError } from '../components/ui/InlineError'
import { SkeletonBlock } from '../components/ui/SkeletonBlock'
import { ClassificationPanel } from '../features/visits/ClassificationPanel'
import { FlowPlanPanel } from '../features/visits/FlowPlanPanel'
import { OverrideHistoryPanel } from '../features/visits/OverrideHistoryPanel'
import { QueuePriorityPanel } from '../features/visits/QueuePriorityPanel'
import { VisitHeaderCard } from '../features/visits/VisitHeaderCard'
import { WaitEstimatePanel } from '../features/visits/WaitEstimatePanel'
import { useVisitActions } from '../features/visits/useVisitActions'

export function VisitDetailPage() {
  const { id } = useParams<{ id: string }>()
  const { user } = useAuth()
  const visitId = Number(id)
  const validId = Number.isInteger(visitId) && visitId > 0

  const query = useQuery({
    queryKey: ['visit', visitId],
    queryFn: () => getVisit(visitId),
    enabled: validId,
  })
  const actions = useVisitActions(visitId)

  if (!validId) return <NotFoundCard />
  if (query.isLoading) return <DetailSkeleton />

  if (query.isError) {
    const apiError = normalizeApiError(query.error)
    if (apiError.status === 404) return <NotFoundCard />
    if (apiError.status === 403) return <AccessRestricted />
    return (
      <Card>
        <InlineError
          message={apiError.message}
          onRetry={() => void query.refetch()}
        />
      </Card>
    )
  }

  const visit = query.data
  if (!visit || !user) return null
  const role = user.role

  return (
    <div className="space-y-6">
      <Link
        to="/visits"
        className="inline-flex items-center gap-1 text-sm text-ink-muted transition-colors hover:text-ink"
      >
        ← Back to visits
      </Link>

      <VisitHeaderCard visit={visit} />

      <div className="grid gap-6 lg:grid-cols-2">
        <ClassificationPanel visit={visit} actions={actions} role={role} />
        <QueuePriorityPanel visit={visit} actions={actions} role={role} />
        <WaitEstimatePanel visit={visit} actions={actions} role={role} />
        <FlowPlanPanel visit={visit} actions={actions} role={role} />
      </div>

      <OverrideHistoryPanel visitId={visit.id} role={role} />
    </div>
  )
}

function DetailSkeleton() {
  return (
    <div className="space-y-6">
      <SkeletonBlock className="h-28" />
      <div className="grid gap-6 lg:grid-cols-2">
        <SkeletonBlock className="h-48" />
        <SkeletonBlock className="h-48" />
        <SkeletonBlock className="h-48" />
        <SkeletonBlock className="h-48" />
      </div>
    </div>
  )
}

function NotFoundCard() {
  return (
    <Card>
      <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-border-strong bg-parchment/60 px-6 py-12 text-center">
        <p className="font-serif text-lg text-ink">Visit not found</p>
        <p className="max-w-sm text-sm text-ink-muted">
          This visit does not exist or is no longer available.
        </p>
        <Link
          to="/visits"
          className="rounded-lg border border-border-strong bg-elevated px-4 py-2 text-sm font-medium text-ink transition-colors hover:bg-sand"
        >
          Back to visits
        </Link>
      </div>
    </Card>
  )
}
