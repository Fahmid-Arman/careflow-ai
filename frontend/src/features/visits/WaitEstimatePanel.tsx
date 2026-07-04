import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { EmptyState } from '../../components/ui/EmptyState'
import { FormError } from '../../components/ui/FormError'
import { formatMinutes } from '../../lib/format'
import { canEstimateWaitTime } from '../../auth/roleAccess'
import type { UserRole, VisitDetail } from '../../api/types'
import type { VisitActions } from './useVisitActions'

interface WaitEstimatePanelProps {
  visit: VisitDetail
  actions: VisitActions
  role: UserRole
}

export function WaitEstimatePanel({ visit, actions, role }: WaitEstimatePanelProps) {
  const estimate = visit.wait_estimate
  const canEstimate = canEstimateWaitTime(role)
  const { estimateWait } = actions

  return (
    <Card
      title="Wait estimate"
      subtitle="Deterministic queue wait and service time."
      action={
        canEstimate ? (
          <Button
            size="sm"
            variant="secondary"
            onClick={() => estimateWait.mutate()}
            disabled={estimateWait.isPending}
          >
            {estimateWait.isPending ? 'Estimating…' : 'Estimate wait'}
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-3">
        {estimate ? (
          <>
            <div>
              <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
                Total expected
              </p>
              <p className="stat-number font-serif text-2xl font-medium text-ink">
                {formatMinutes(estimate.total_minutes)}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <p className="text-xs text-ink-muted">Queue wait</p>
                <p className="text-ink">{formatMinutes(estimate.queue_wait_minutes)}</p>
              </div>
              <div>
                <p className="text-xs text-ink-muted">Service</p>
                <p className="text-ink">{formatMinutes(estimate.service_minutes)}</p>
              </div>
            </div>
            {estimate.department && (
              <p className="text-xs text-ink-faint">
                {estimate.department.name} · {estimate.method}
              </p>
            )}
          </>
        ) : (
          <EmptyState
            title="No wait estimate yet"
            hint="Generate an estimate of queue wait and service time."
          />
        )}

        {!canEstimate && (
          <p className="text-xs text-ink-faint">
            Your role cannot generate wait estimates.
          </p>
        )}
        <FormError error={estimateWait.error} />
      </div>
    </Card>
  )
}
