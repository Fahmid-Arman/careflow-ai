import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'

const COLUMNS = ['Pending', 'In Progress', 'Done', 'Skipped']

export function FlowBoardPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-2xl font-semibold text-ink">Flow board</h1>
        <p className="mt-1 text-sm text-ink-muted">
          OPD and diagnostic steps across all active visits, grouped by status.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {COLUMNS.map((column) => (
          <Card key={column} title={column}>
            <EmptyState
              title="No steps yet"
              hint="Step cards arrive in the flow-board phase."
            />
          </Card>
        ))}
      </div>
    </div>
  )
}
