import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'

export function VisitsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-2xl font-semibold text-ink">Visits</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Every synthetic patient visit, filterable by status, department, and lane.
        </p>
      </div>

      <Card title="Visit list">
        <EmptyState
          title="The visit list arrives in the workflow phase"
          hint="This page will read paginated visits from /api/v1/visits/ and link to each visit's detail."
        />
      </Card>
    </div>
  )
}
