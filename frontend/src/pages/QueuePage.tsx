import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'

export function QueuePage() {
  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-ink">Live queue</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Deterministic service order: emergency tier first, then priority score.
          </p>
        </div>
        <Badge tone="sage">Auto-refresh planned</Badge>
      </div>

      <Card
        title="Ordered queue"
        subtitle="Priority scores, tiers, and wait hints per department."
      >
        <EmptyState
          title="The live queue table arrives in the queue phase"
          hint="This page will read the ordered queue from /api/v1/queue/ with department and lane filters."
        />
      </Card>
    </div>
  )
}
