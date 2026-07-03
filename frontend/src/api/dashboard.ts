import { apiClient } from './client'
import type { DashboardStats } from './types'

export async function getDashboardStats(date?: string): Promise<DashboardStats> {
  const response = await apiClient.get<DashboardStats>('/dashboard/stats/', {
    params: date ? { date } : undefined,
  })
  return response.data
}
