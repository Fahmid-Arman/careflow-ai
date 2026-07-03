import { apiClient } from './client'
import type {
  PaginatedResponse, PatientDetail, PatientListItem, PatientSex,
} from './types'

export interface PatientListParams {
  q?: string
  page?: number
}

export interface CreatePatientPayload {
  full_name: string
  age: number
  sex?: PatientSex
  phone?: string
  risk_flag?: boolean
  notes?: string
}

export async function getPatients(
  params?: PatientListParams,
): Promise<PaginatedResponse<PatientListItem>> {
  const response = await apiClient.get<PaginatedResponse<PatientListItem>>(
    '/patients/',
    { params },
  )
  return response.data
}

export async function createPatient(
  payload: CreatePatientPayload,
): Promise<PatientListItem> {
  const response = await apiClient.post<PatientListItem>('/patients/', payload)
  return response.data
}

export async function getPatient(id: number): Promise<PatientDetail> {
  const response = await apiClient.get<PatientDetail>(`/patients/${id}/`)
  return response.data
}
