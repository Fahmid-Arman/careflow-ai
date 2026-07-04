import { Link } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { markVisitWaiting } from '../../api/visits'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { FormError } from '../../components/ui/FormError'
import { canMarkVisitWaiting } from '../../auth/roleAccess'
import { queueStateLabel, queueStateTone } from '../queue/queueMeta'
import type { QueueEntrySummary, UserRole } from '../../api/types'

interface IntakeQueueStepProps {
  visitId: number
  role: UserRole
  queueEntry: QueueEntrySummary | null
  onMarkedWaiting: (entry: QueueEntrySummary) => void
}

export function IntakeQueueStep({
  visitId,
  role,
  queueEntry,
  onMarkedWaiting,
}: IntakeQueueStepProps) {
  const queryClient = useQueryClient()
  const canMarkWaiting = canMarkVisitWaiting(role)

  const mutation = useMutation({
    mutationFn: () => markVisitWaiting(visitId),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ['visit', visitId] })
      queryClient.invalidateQueries({ queryKey: ['visits'] })
      queryClient.invalidateQueries({ queryKey: ['queue'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] })
      onMarkedWaiting(result.queue_entry)
    },
  })

  if (!canMarkWaiting) {
    return (
      <p className="text-sm text-ink-faint">
        Your role cannot send visits to the waiting queue.
      </p>
    )
  }

  if (queueEntry) {
    return (
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-sage/40 bg-sage-tint px-4 py-3">
          <Badge tone="sage">Queued</Badge>
          <span className="text-sm text-ink">
            {queueEntry.department.name}
          </span>
          <Badge tone={queueStateTone(queueEntry.state)}>
            {queueStateLabel(queueEntry.state)}
          </Badge>
        </div>
        <div className="flex flex-wrap gap-3 text-sm">
          <Link
            to={`/visits/${visitId}`}
            className="font-medium text-terracotta hover:text-terracotta-hover"
          >
            Open visit detail
          </Link>
          <Link
            to="/queue"
            className="font-medium text-terracotta hover:text-terracotta-hover"
          >
            View live queue
          </Link>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <FormError error={mutation.error} />
      <Button onClick={() => mutation.mutate()} disabled={mutation.isPending}>
        {mutation.isPending ? 'Marking waiting…' : 'Mark waiting'}
      </Button>
    </div>
  )
}
