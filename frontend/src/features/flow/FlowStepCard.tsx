import { Link } from 'react-router-dom'

import { Button } from '../../components/ui/Button'
import { FormError } from '../../components/ui/FormError'
import { formatMinutes } from '../../lib/format'
import { canAdvanceStepType } from '../../auth/roleAccess'
import { StepStatusBadge } from './StepStatusBadge'
import { StepTypeBadge } from './StepTypeBadge'
import { stepTransitions } from './flowMeta'
import { useStepActions } from './useStepActions'
import type { DiagnosticStep, StepStatus, UserRole } from '../../api/types'

const PRIMARY_TARGETS = new Set<StepStatus>(['IN_PROGRESS', 'DONE'])

interface FlowStepCardProps {
  step: DiagnosticStep
  role: UserRole
}

export function FlowStepCard({ step, role }: FlowStepCardProps) {
  const advance = useStepActions(step.id, step.visit)
  const transitions = stepTransitions(step.status)
  const mayAdvance = canAdvanceStepType(role, step.step_type)
  const showActions = mayAdvance && transitions.length > 0

  return (
    <div className="space-y-3 rounded-lg border border-border bg-elevated px-4 py-3 shadow-card">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-ink">
            <span className="text-ink-faint">{step.sequence}.</span> {step.label}
          </p>
          <Link
            to={`/visits/${step.visit}`}
            className="text-xs font-medium text-terracotta hover:text-terracotta-hover"
          >
            {step.visit_code}
          </Link>
        </div>
        <StepStatusBadge status={step.status} />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <StepTypeBadge type={step.step_type} />
        {step.department && (
          <span className="text-xs text-ink-muted">{step.department.name}</span>
        )}
        <span className="text-xs text-ink-faint">
          {formatMinutes(step.expected_minutes)}
        </span>
      </div>

      {showActions ? (
        <div className="flex flex-wrap gap-2">
          {transitions.map((transition) => (
            <Button
              key={transition.status}
              size="sm"
              variant={PRIMARY_TARGETS.has(transition.status) ? 'primary' : 'secondary'}
              onClick={() => advance.mutate(transition.status)}
              disabled={advance.isPending}
            >
              {advance.isPending && advance.variables === transition.status
                ? 'Working…'
                : transition.label}
            </Button>
          ))}
        </div>
      ) : transitions.length > 0 ? (
        <p className="text-xs text-ink-faint">View only for your role.</p>
      ) : null}

      <FormError error={advance.error} />
    </div>
  )
}
