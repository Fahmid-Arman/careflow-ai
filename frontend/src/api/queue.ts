import { apiClient } from './client'
import type { CountedResponse, QueueItem } from './types'

export interface QueueFilters {
  department?: string | number
  service_lane?: string | number
  state?: string
}

export async function getQueue(
  filters?: QueueFilters,
): Promise<CountedResponse<QueueItem>> {
  const response = await apiClient.get<CountedResponse<QueueItem>>('/queue/', {
    params: filters,
  })
  return response.data
}
