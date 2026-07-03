import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'

const STEPS = [
  'Find or register a synthetic patient',
  'Create the visit with intake details',
  'Run service-lane classification',
  'Send the visit to the waiting queue',
]

export function IntakePage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-2xl font-semibold text-ink">Patient intake</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Front-desk workflow from registration to the waiting queue.
        </p>
      </div>

      <Card title="Intake workflow" subtitle="Four steps, one calm flow.">
        <ol className="mb-6 grid gap-3 sm:grid-cols-2">
          {STEPS.map((step, index) => (
            <li
              key={step}
              className="flex items-start gap-3 rounded-lg border border-border bg-parchment/70 px-4 py-3"
            >
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-terracotta-tint font-serif text-sm font-semibold text-terracotta-hover">
                {index + 1}
              </span>
              <span className="text-sm text-ink">{step}</span>
            </li>
          ))}
        </ol>
        <EmptyState
          title="The intake form arrives in the workflow phase"
          hint="It will use the patients, visits, classify, and mark-waiting endpoints."
        />
      </Card>
    </div>
  )
}
