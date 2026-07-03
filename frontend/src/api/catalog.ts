import { apiClient } from './client'
import type {
  Department, PaginatedResponse, Provider, ServiceLane,
} from './types'

export async function getDepartments(): Promise<Department[]> {
  const response =
    await apiClient.get<PaginatedResponse<Department>>('/departments/')
  return response.data.results
}

export async function getServiceLanes(): Promise<ServiceLane[]> {
  const response =
    await apiClient.get<PaginatedResponse<ServiceLane>>('/service-lanes/')
  return response.data.results
}

export async function getProviders(): Promise<Provider[]> {
  const response =
    await apiClient.get<PaginatedResponse<Provider>>('/providers/')
  return response.data.results
}
