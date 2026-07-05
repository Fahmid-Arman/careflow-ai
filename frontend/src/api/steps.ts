import { apiClient } from './client'
import type { DiagnosticStep, PaginatedResponse, StepStatus } from './types'

export interface StepListParams {
  status?: StepStatus
  department?: string | number
  step_type?: string
  page?: number
}

export async function getDiagnosticSteps(
  params: StepListParams = {},
): Promise<PaginatedResponse<DiagnosticStep>> {
  // Omit blank filters so the backend applies its defaults instead of empty params.
  const query: Record<string, string> = {}
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      query[key] = String(value)
    }
  }
  const response = await apiClient.get<PaginatedResponse<DiagnosticStep>>(
    '/diagnostic-steps/',
    { params: Object.keys(query).length > 0 ? query : undefined },
  )
  return response.data
}

export async function advanceDiagnosticStep(
  id: number,
  status: StepStatus,
): Promise<DiagnosticStep> {
  const response = await apiClient.post<DiagnosticStep>(
    `/diagnostic-steps/${id}/advance/`,
    { status },
  )
  return response.data
}
