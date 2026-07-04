import { apiClient } from './client'
import type {
  ClassificationResult,
  CountedResponse,
  DecisionType,
  OverrideType,
  PaginatedResponse,
  QueueEntrySummary,
  StaffOverride,
  UrgencyHint,
  VisitDetail,
  VisitFlowPlan,
  VisitListItem,
  VisitType,
  WaitTimeEstimate,
} from './types'

export interface VisitListParams {
  status?: string
  department?: string | number
  service_lane?: string | number
  patient?: number
  page?: number
}

export interface CreateVisitPayload {
  patient: number
  visit_type: VisitType
  chief_complaint_text: string
  urgency_hint?: UrgencyHint
  risk_flag?: boolean
  service_lane?: number | null
  department?: number | null
  assigned_provider?: number | null
}

export interface MarkWaitingPayload {
  department?: number | null
  service_lane?: number | null
  assigned_provider?: number | null
}

export interface CreateOverridePayload {
  override_type: OverrideType
  decision_type: DecisionType
  system_recommendation: Record<string, unknown>
  staff_decision: Record<string, unknown>
  reason: string
  apply_decision?: boolean
  related_classification?: number | null
  related_wait_estimate?: number | null
  related_flow_plan?: number | null
  related_step?: number | null
}

export async function getVisits(
  params: VisitListParams = {},
): Promise<PaginatedResponse<VisitListItem>> {
  // Omit blank filters so the backend applies its defaults instead of empty params.
  const query: Record<string, string> = {}
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      query[key] = String(value)
    }
  }
  const response = await apiClient.get<PaginatedResponse<VisitListItem>>(
    '/visits/',
    { params: Object.keys(query).length > 0 ? query : undefined },
  )
  return response.data
}

export async function createVisit(
  payload: CreateVisitPayload,
): Promise<VisitDetail> {
  const response = await apiClient.post<VisitDetail>('/visits/', payload)
  return response.data
}

export async function getVisit(id: number): Promise<VisitDetail> {
  const response = await apiClient.get<VisitDetail>(`/visits/${id}/`)
  return response.data
}

export async function classifyVisit(id: number): Promise<ClassificationResult> {
  const response = await apiClient.post<ClassificationResult>(
    `/visits/${id}/classify/`,
    {},
  )
  return response.data
}

export interface PriorityResult {
  visit: number
  visit_code: string
  priority_score: number
  tier: number
  breakdown: Record<string, number | string | null>
}

export async function recalculatePriority(id: number): Promise<PriorityResult> {
  const response = await apiClient.post<PriorityResult>(
    `/visits/${id}/recalculate-priority/`,
    {},
  )
  return response.data
}

export async function createWaitEstimate(
  id: number,
  payload?: { queue_entry?: number | null; department?: number | null; persist?: boolean },
): Promise<WaitTimeEstimate> {
  const response = await apiClient.post<WaitTimeEstimate>(
    `/visits/${id}/wait-estimate/`,
    payload ?? {},
  )
  return response.data
}

export async function generateFlowPlan(
  id: number,
  payload?: { replace_existing?: boolean },
): Promise<VisitFlowPlan> {
  const response = await apiClient.post<VisitFlowPlan>(
    `/visits/${id}/flow-plan/`,
    payload ?? {},
  )
  return response.data
}

export async function markVisitWaiting(
  id: number,
  payload?: MarkWaitingPayload,
): Promise<{ visit: VisitDetail; queue_entry: QueueEntrySummary }> {
  const response = await apiClient.post<{
    visit: VisitDetail
    queue_entry: QueueEntrySummary
  }>(`/visits/${id}/mark-waiting/`, payload ?? {})
  return response.data
}

export async function getOverrides(
  id: number,
): Promise<CountedResponse<StaffOverride>> {
  const response = await apiClient.get<CountedResponse<StaffOverride>>(
    `/visits/${id}/overrides/`,
  )
  return response.data
}

export async function createOverride(
  id: number,
  payload: CreateOverridePayload,
): Promise<StaffOverride> {
  const response = await apiClient.post<StaffOverride>(
    `/visits/${id}/overrides/`,
    payload,
  )
  return response.data
}
