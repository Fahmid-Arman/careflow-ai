/** Types mirroring the CareFlow AI backend API response shapes. */

export type UserRole =
  | 'ADMIN'
  | 'FRONT_DESK'
  | 'TRIAGE_NURSE'
  | 'PROVIDER'
  | 'DIAGNOSTIC_STAFF'

export interface CurrentUser {
  id: number
  username: string
  role: UserRole
  role_display: string
}

/** Standard DRF page envelope used by the new list endpoints. */
export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

/** Compact `{count, results}` envelope used by queue and override history. */
export interface CountedResponse<T> {
  count: number
  results: T[]
}

export interface DepartmentSummary {
  id: number
  code: string
  name: string
}

export interface Department extends DepartmentSummary {
  floor: number | null
  base_service_minutes: number
  parallel_capacity: number
  is_active: boolean
}

export interface ServiceLaneSummary {
  id: number
  code: string
  name: string
}

export interface ServiceLane extends ServiceLaneSummary {
  base_priority: number
  base_service_minutes: number
  requires_diagnostic_flow: boolean
  default_department: DepartmentSummary | null
  is_active: boolean
}

export interface Provider {
  id: number
  display_name: string
  specialization_label: string
  average_consultation_minutes: number
  is_available: boolean
  department: DepartmentSummary
  user: { id: number; username: string }
}

export interface ProviderSummary {
  id: number
  display_name: string
  specialization_label: string
}

export type PatientSex = 'MALE' | 'FEMALE' | 'OTHER' | 'UNSPECIFIED'

export interface PatientListItem {
  id: number
  patient_code: string
  full_name: string
  age: number
  sex: PatientSex
  phone: string
  risk_flag: boolean
  is_synthetic: boolean
  created_at: string
}

export type Patient = PatientListItem

export interface PatientVisitSummary {
  id: number
  visit_code: string
  status: VisitStatus
  arrival_time: string
  service_lane_code: string | null
}

export interface PatientDetail extends PatientListItem {
  notes: string
  visits: PatientVisitSummary[]
}

export type VisitStatus =
  | 'REGISTERED'
  | 'WAITING'
  | 'CALLED'
  | 'IN_SERVICE'
  | 'IN_DIAGNOSTIC'
  | 'COMPLETED'
  | 'CANCELLED'

export type VisitType = 'WALK_IN' | 'APPOINTMENT'

export type UrgencyHint = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL' | 'UNKNOWN'

export interface VisitListItem {
  id: number
  visit_code: string
  patient: { id: number; patient_code: string; full_name: string }
  status: VisitStatus
  visit_type: VisitType
  urgency_hint: UrgencyHint
  risk_flag: boolean
  priority_score: number
  service_lane: ServiceLaneSummary | null
  department: DepartmentSummary | null
  arrival_time: string
}

export interface ClassificationResult {
  id: number
  visit: number
  visit_code: string
  predicted_lane: ServiceLaneSummary
  predicted_urgency: UrgencyHint
  confidence: number
  method: 'RULE_BASED' | 'ML_MODEL'
  model_version: string
  is_current: boolean
  explanation: {
    rule: string
    matched_terms: string[]
    reason: string
    signals: Record<string, unknown>
    adjustments: string[]
    note: string
  }
  created_at: string
}

export interface WaitTimeEstimate {
  id: number | null
  visit: number
  visit_code: string
  department: DepartmentSummary | null
  queue_entry: number | null
  queue_wait_minutes: number
  service_minutes: number
  total_minutes: number
  method: 'DETERMINISTIC_V1' | 'MANUAL_OVERRIDE'
  inputs: Record<string, unknown>
  created_at: string | null
}

export type StepStatus =
  | 'PENDING'
  | 'IN_PROGRESS'
  | 'DONE'
  | 'SKIPPED'
  | 'CANCELLED'

export interface DiagnosticStep {
  id: number
  flow_plan: number
  visit: number
  visit_code: string
  sequence: number
  step_type: string
  label: string
  department: DepartmentSummary | null
  status: StepStatus
  expected_minutes: number
  started_at: string | null
  completed_at: string | null
}

export interface VisitFlowPlan {
  id: number
  visit: number
  visit_code: string
  method: string
  total_expected_minutes: number
  is_current: boolean
  generated_at: string
  steps: DiagnosticStep[]
}

export type OverrideType =
  | 'LANE_CLASSIFICATION'
  | 'PRIORITY_SCORE'
  | 'WAIT_TIME_ESTIMATE'
  | 'FLOW_PLAN'
  | 'STEP_STATUS'
  | 'ROUTING'

export type DecisionType = 'ACCEPT_RECOMMENDATION' | 'OVERRIDE_RECOMMENDATION'

export interface StaffOverride {
  id: number
  visit: number
  visit_code: string
  override_type: OverrideType
  decision_type: DecisionType
  system_recommendation: Record<string, unknown>
  staff_decision: Record<string, unknown>
  reason: string
  applied: boolean
  applied_at: string | null
  staff: { id: number; username: string }
  related_classification: number | null
  related_wait_estimate: number | null
  related_flow_plan: number | null
  related_step: number | null
  created_at: string
}

export interface QueueEntrySummary {
  id: number
  department: DepartmentSummary
  state: string
  priority_score: number
  enqueued_at: string
}

export interface VisitDetail extends VisitListItem {
  chief_complaint_text: string
  assigned_provider: ProviderSummary | null
  started_at: string | null
  completed_at: string | null
  cancelled_at: string | null
  created_at: string
  classification: ClassificationResult | null
  queue_entry: QueueEntrySummary | null
  wait_estimate: WaitTimeEstimate | null
  flow_plan: VisitFlowPlan | null
  overrides: StaffOverride[]
}

export interface QueueItem {
  queue_entry: number
  visit: number
  visit_code: string
  patient_code: string
  department: DepartmentSummary
  service_lane: ServiceLaneSummary | null
  state: string
  priority_score: number
  tier: number
  breakdown: Record<string, number | string | null>
  enqueued_at: string
}

export interface DashboardStats {
  date: string
  summary: {
    visits_today: number
    active_visits: number
    waiting_visits: number
    in_service_visits: number
    completed_visits: number
    cancelled_visits: number
    active_queue_entries: number
    emergency_waiting: number
    average_estimated_wait_minutes: number
    average_total_estimated_minutes: number
    override_rate_percent: number
  }
  by_service_lane: Array<{
    service_lane_id: number
    code: string
    name: string
    active_visits: number
    waiting_visits: number
    completed_visits: number
    average_priority_score: number
  }>
  by_department: Array<{
    department_id: number
    code: string
    name: string
    active_queue_entries: number
    waiting_entries: number
    in_service_entries: number
    parallel_capacity: number
    load_ratio: number
    is_overloaded: boolean
  }>
  flow_steps: {
    pending: number
    in_progress: number
    done: number
    skipped: number
    cancelled: number
  }
  overrides: {
    total_decisions: number
    accepted: number
    overridden: number
    applied: number
    override_rate_percent: number
    by_type: Array<{ override_type: OverrideType; count: number }>
  }
  busiest: {
    department: {
      department_id: number
      code: string
      name: string
      active_queue_entries: number
    } | null
    service_lane: {
      service_lane_id: number
      code: string
      name: string
      active_visits: number
    } | null
  }
}
