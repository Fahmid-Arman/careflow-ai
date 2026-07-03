import { apiClient } from './client'
import type { DiagnosticStep, PaginatedResponse, StepStatus } from './types'

export interface StepListParams {
  status?: StepStatus
  department?: string | number
  step_type?: string
  page?: number
}

export async function getDiagnosticSteps(
  params?: StepListParams,
): Promise<PaginatedResponse<DiagnosticStep>> {
  const response = await apiClient.get<PaginatedResponse<DiagnosticStep>>(
    '/diagnostic-steps/',
    { params },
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
