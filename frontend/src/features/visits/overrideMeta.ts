import type { DecisionType, OverrideType } from '../../api/types'

export const OVERRIDE_TYPE_LABELS: Record<OverrideType, string> = {
  LANE_CLASSIFICATION: 'Lane classification',
  PRIORITY_SCORE: 'Priority score',
  WAIT_TIME_ESTIMATE: 'Wait-time estimate',
  FLOW_PLAN: 'Flow plan',
  STEP_STATUS: 'Step status',
  ROUTING: 'Routing',
}

export const DECISION_TYPE_LABELS: Record<DecisionType, string> = {
  ACCEPT_RECOMMENDATION: 'Accepted recommendation',
  OVERRIDE_RECOMMENDATION: 'Overrode recommendation',
}

export function overrideTypeLabel(type: string): string {
  return OVERRIDE_TYPE_LABELS[type as OverrideType] ?? type
}

export function decisionTypeLabel(type: string): string {
  return DECISION_TYPE_LABELS[type as DecisionType] ?? type
}
