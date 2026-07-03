import { useParams } from 'react-router-dom'

import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'

const SECTIONS = [
  {
    title: 'Classification',
    hint: 'Suggested service lane, confidence, and rule explanation.',
  },
  {
    title: 'Priority',
    hint: 'Score, tier, and the full calculation breakdown.',
  },
  {
    title: 'Wait estimate',
    hint: 'Queue wait, service time, and total expected minutes.',
  },
  {
    title: 'Flow plan',
    hint: 'Ordered clinic steps with role-gated advance actions.',
  },
  {
    title: 'Staff decisions',
    hint: 'Override history: system recommendation vs. staff decision.',
  },
]

export function VisitDetailPage() {
  const { id } = useParams<{ id: string }>()

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <h1 className="font-serif text-2xl font-semibold text-ink">
          Visit #{id}
        </h1>
        <Badge tone="neutral">Placeholder</Badge>
      </div>
      <p className="text-sm text-ink-muted">
        The aggregate view of one visit: intake, classification, queue state,
        wait estimate, flow plan, and every staff decision.
      </p>

      <div className="grid gap-4 lg:grid-cols-2">
        {SECTIONS.map((section) => (
          <Card key={section.title} title={section.title}>
            <EmptyState title="Coming in the workflow phase" hint={section.hint} />
          </Card>
        ))}
      </div>
    </div>
  )
}
