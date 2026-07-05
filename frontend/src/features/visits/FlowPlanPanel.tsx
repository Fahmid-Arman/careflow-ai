import { Link } from 'react-router-dom'

import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { EmptyState } from '../../components/ui/EmptyState'
import { FormError } from '../../components/ui/FormError'
import { formatMinutes } from '../../lib/format'
import { canGenerateFlowPlan } from '../../auth/roleAccess'
import type { StepStatus, UserRole, VisitDetail } from '../../api/types'
import type { VisitActions } from './useVisitActions'

const STEP_STATUS_TONE: Record<StepStatus, 'neutral' | 'sage' | 'amber'> = {
  PENDING: 'neutral',
  IN_PROGRESS: 'amber',
  DONE: 'sage',
  SKIPPED: 'neutral',
  CANCELLED: 'neutral',
}

interface FlowPlanPanelProps {
  visit: VisitDetail
  actions: VisitActions
  role: UserRole
}

export function FlowPlanPanel({ visit, actions, role }: FlowPlanPanelProps) {
  const plan = visit.flow_plan
  const canGenerate = canGenerateFlowPlan(role)
  const { generateFlow } = actions

  return (
    <Card
      title="Flow plan"
      subtitle="Ordered clinic steps for this visit."
      action={
        canGenerate ? (
          <Button
            size="sm"
            variant="secondary"
            onClick={() => generateFlow.mutate()}
            disabled={generateFlow.isPending}
          >
            {generateFlow.isPending
              ? 'Generating…'
              : plan
                ? 'Regenerate'
                : 'Generate flow plan'}
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-3">
        {plan ? (
          <>
            <div className="flex flex-wrap items-center gap-2">
              {plan.is_current && <Badge tone="sage">Current</Badge>}
              <Badge tone="neutral">{plan.steps.length} steps</Badge>
              <Badge tone="brass">
                {formatMinutes(plan.total_expected_minutes)} expected
              </Badge>
            </div>
            <ol className="space-y-2">
              {plan.steps.map((step) => (
                <li
                  key={step.id}
                  className="flex items-center gap-3 rounded-lg border border-border bg-parchment/60 px-3 py-2"
                >
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-sand font-serif text-xs font-semibold text-ink">
                    {step.sequence}
                  </span>
                  <span className="flex-1 text-sm text-ink">{step.label}</span>
                  <Badge tone={STEP_STATUS_TONE[step.status]}>{step.status}</Badge>
                </li>
              ))}
            </ol>
            <p className="text-xs text-ink-faint">
              Advance these steps from the{' '}
              <Link to="/flow" className="font-medium text-terracotta hover:text-terracotta-hover">
                Flow Board
              </Link>
              .
            </p>
          </>
        ) : (
          <EmptyState
            title="No flow plan yet"
            hint="Generate an ordered set of clinic steps for this visit."
          />
        )}

        {!canGenerate && (
          <p className="text-xs text-ink-faint">
            Your role cannot generate flow plans.
          </p>
        )}
        <FormError error={generateFlow.error} />
      </div>
    </Card>
  )
}
