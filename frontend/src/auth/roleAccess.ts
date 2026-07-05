import type { OverrideType, UserRole } from '../api/types'

/** Frontend mirror of the backend permission matrix (visits/permissions.py).
 * The UI hides actions a role cannot perform; the backend remains the
 * authority and still returns 403 if anything slips through. */

export function canViewDashboard(role: UserRole): boolean {
  return ['ADMIN', 'FRONT_DESK', 'TRIAGE_NURSE'].includes(role)
}

export function canUseIntake(role: UserRole): boolean {
  return ['ADMIN', 'FRONT_DESK'].includes(role)
}

export function canViewFlowBoard(role: UserRole): boolean {
  return ['ADMIN', 'TRIAGE_NURSE', 'PROVIDER', 'DIAGNOSTIC_STAFF'].includes(role)
}

export function canClassifyVisit(role: UserRole): boolean {
  return ['ADMIN', 'FRONT_DESK', 'TRIAGE_NURSE'].includes(role)
}

export function canRecalculatePriority(role: UserRole): boolean {
  return ['ADMIN', 'TRIAGE_NURSE'].includes(role)
}

export function canEstimateWaitTime(role: UserRole): boolean {
  return ['ADMIN', 'FRONT_DESK', 'TRIAGE_NURSE', 'DIAGNOSTIC_STAFF'].includes(role)
}

export function canGenerateFlowPlan(role: UserRole): boolean {
  return ['ADMIN', 'TRIAGE_NURSE', 'DIAGNOSTIC_STAFF'].includes(role)
}

export function canMarkVisitWaiting(role: UserRole): boolean {
  return ['ADMIN', 'FRONT_DESK', 'TRIAGE_NURSE'].includes(role)
}

export function canAdvanceProviderStep(role: UserRole): boolean {
  return ['ADMIN', 'PROVIDER'].includes(role)
}

export function canAdvanceDiagnosticStep(role: UserRole): boolean {
  return ['ADMIN', 'DIAGNOSTIC_STAFF'].includes(role)
}

const OVERRIDE_TYPE_ROLES: Record<OverrideType, UserRole[]> = {
  LANE_CLASSIFICATION: ['ADMIN', 'TRIAGE_NURSE'],
  PRIORITY_SCORE: ['ADMIN', 'TRIAGE_NURSE'],
  WAIT_TIME_ESTIMATE: ['ADMIN', 'FRONT_DESK', 'TRIAGE_NURSE', 'DIAGNOSTIC_STAFF'],
  FLOW_PLAN: ['ADMIN', 'TRIAGE_NURSE', 'PROVIDER', 'DIAGNOSTIC_STAFF'],
  STEP_STATUS: ['ADMIN', 'PROVIDER', 'DIAGNOSTIC_STAFF'],
  ROUTING: ['ADMIN', 'TRIAGE_NURSE'],
}

export const OVERRIDE_TYPES = Object.keys(OVERRIDE_TYPE_ROLES) as OverrideType[]

export function canCreateOverrideType(
  role: UserRole,
  overrideType: OverrideType,
): boolean {
  return OVERRIDE_TYPE_ROLES[overrideType].includes(role)
}

/** Override types the role may create; empty means no "Record override" action. */
export function availableOverrideTypes(role: UserRole): OverrideType[] {
  return OVERRIDE_TYPES.filter((type) => canCreateOverrideType(role, type))
}

// Step types each role may advance (mirror of visits/permissions.py). A provider
// also needs to own the visit; the backend enforces that and returns 403, which
// the UI surfaces inline, so the type check is enough to decide button visibility.
const PROVIDER_STEP_TYPES = new Set([
  'DOCTOR_REVIEW',
  'DOCTOR_CONSULTATION',
  'EMERGENCY_DESK',
  'URGENT_REVIEW',
])
const DIAGNOSTIC_STAFF_STEP_TYPES = new Set([
  'REGISTRATION',
  'PAYMENT',
  'SAMPLE_COLLECTION',
  'IMAGING',
  'REPORT_COLLECTION',
  'PHARMACY',
  'ADMIN_BILLING',
])

export function canAdvanceStepType(role: UserRole, stepType: string): boolean {
  if (role === 'ADMIN') return true
  if (role === 'PROVIDER') return PROVIDER_STEP_TYPES.has(stepType)
  if (role === 'DIAGNOSTIC_STAFF') return DIAGNOSTIC_STAFF_STEP_TYPES.has(stepType)
  return false
}
