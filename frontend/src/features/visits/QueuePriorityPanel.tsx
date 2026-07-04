import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { FormError } from '../../components/ui/FormError'
import { formatDateTime } from '../../lib/format'
import { canMarkVisitWaiting, canRecalculatePriority } from '../../auth/roleAccess'
import { queueStateLabel, queueStateTone } from '../queue/queueMeta'
import type { UserRole, VisitDetail } from '../../api/types'
import type { VisitActions } from './useVisitActions'

interface QueuePriorityPanelProps {
  visit: VisitDetail
  actions: VisitActions
  role: UserRole
}

export function QueuePriorityPanel({ visit, actions, role }: QueuePriorityPanelProps) {
  const entry = visit.queue_entry
  const { recalculate, markWaiting } = actions
  const priority = recalculate.data
  const canRecalculate = canRecalculatePriority(role)
  const canMarkWaiting = canMarkVisitWaiting(role) && !entry

  return (
    <Card
      title="Queue & priority"
      subtitle="Active queue position and priority scoring."
      action={
        canRecalculate ? (
          <Button
            size="sm"
            variant="secondary"
            onClick={() => recalculate.mutate()}
            disabled={recalculate.isPending}
          >
            {recalculate.isPending ? 'Recalculating…' : 'Recalculate'}
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-4">
          <div>
            <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
              Priority score
            </p>
            <p className="stat-number font-serif text-2xl font-medium text-ink">
              {priority ? priority.priority_score : visit.priority_score}
            </p>
          </div>
          {priority && (
            <Badge tone={priority.tier === 0 ? 'terracotta' : 'sage'}>
              {priority.tier === 0 ? 'Emergency · tier 0' : `Standard · tier ${priority.tier}`}
            </Badge>
          )}
        </div>

        {entry ? (
          <div className="rounded-lg border border-border bg-parchment/60 px-4 py-3 text-sm">
            <div className="flex items-center justify-between gap-3">
              <span className="text-ink">{entry.department.name}</span>
              <Badge tone={queueStateTone(entry.state)}>
                {queueStateLabel(entry.state)}
              </Badge>
            </div>
            <p className="mt-1 text-xs text-ink-muted">
              Enqueued {formatDateTime(entry.enqueued_at)}
            </p>
          </div>
        ) : (
          <p className="text-sm text-ink-muted">Not in the active queue.</p>
        )}

        {priority && (
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
            {Object.entries(priority.breakdown).map(([key, value]) => (
              <div key={key} className="flex justify-between gap-2">
                <dt className="text-ink-muted">{key.replace(/_/g, ' ')}</dt>
                <dd className="text-ink">{value ?? '—'}</dd>
              </div>
            ))}
          </dl>
        )}

        {canMarkWaiting && (
          <div className="border-t border-border pt-3">
            <Button
              size="sm"
              onClick={() => markWaiting.mutate()}
              disabled={markWaiting.isPending}
            >
              {markWaiting.isPending ? 'Marking waiting…' : 'Mark waiting'}
            </Button>
          </div>
        )}
        {markWaiting.isSuccess && markWaiting.data && (
          <p className="text-xs font-medium text-sage-deep">
            Queued into {markWaiting.data.queue_entry.department.name}.
          </p>
        )}
        <FormError error={recalculate.error} />
        <FormError error={markWaiting.error} />
      </div>
    </Card>
  )
}
