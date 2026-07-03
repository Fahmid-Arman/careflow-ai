import { describe, expect, it } from 'vitest'

import {
  canAdvanceDiagnosticStep,
  canAdvanceProviderStep,
  canClassifyVisit,
  canCreateOverrideType,
  canRecalculatePriority,
  canUseIntake,
  canViewDashboard,
  canViewFlowBoard,
} from '../auth/roleAccess'

describe('roleAccess', () => {
  it('lets ADMIN view the dashboard', () => {
    expect(canViewDashboard('ADMIN')).toBe(true)
  })

  it('keeps PROVIDER off the dashboard', () => {
    expect(canViewDashboard('PROVIDER')).toBe(false)
  })

  it('lets FRONT_DESK use intake', () => {
    expect(canUseIntake('FRONT_DESK')).toBe(true)
    expect(canUseIntake('DIAGNOSTIC_STAFF')).toBe(false)
  })

  it('lets TRIAGE_NURSE recalculate priority', () => {
    expect(canRecalculatePriority('TRIAGE_NURSE')).toBe(true)
    expect(canRecalculatePriority('FRONT_DESK')).toBe(false)
  })

  it('keeps PROVIDER away from classification', () => {
    expect(canClassifyVisit('PROVIDER')).toBe(false)
    expect(canClassifyVisit('FRONT_DESK')).toBe(true)
  })

  it('lets DIAGNOSTIC_STAFF view the flow board', () => {
    expect(canViewFlowBoard('DIAGNOSTIC_STAFF')).toBe(true)
    expect(canViewFlowBoard('FRONT_DESK')).toBe(false)
  })

  it('mirrors the step-advance split between provider and diagnostic staff', () => {
    expect(canAdvanceProviderStep('PROVIDER')).toBe(true)
    expect(canAdvanceProviderStep('DIAGNOSTIC_STAFF')).toBe(false)
    expect(canAdvanceDiagnosticStep('DIAGNOSTIC_STAFF')).toBe(true)
    expect(canAdvanceDiagnosticStep('PROVIDER')).toBe(false)
  })

  it('mirrors the override-type matrix', () => {
    expect(canCreateOverrideType('TRIAGE_NURSE', 'PRIORITY_SCORE')).toBe(true)
    expect(canCreateOverrideType('FRONT_DESK', 'PRIORITY_SCORE')).toBe(false)
    expect(canCreateOverrideType('FRONT_DESK', 'WAIT_TIME_ESTIMATE')).toBe(true)
    expect(canCreateOverrideType('TRIAGE_NURSE', 'STEP_STATUS')).toBe(false)
    expect(canCreateOverrideType('PROVIDER', 'STEP_STATUS')).toBe(true)
    expect(canCreateOverrideType('ADMIN', 'ROUTING')).toBe(true)
  })
})
