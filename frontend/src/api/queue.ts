import { apiClient } from './client'
import type { CountedResponse, QueueItem } from './types'

export interface QueueFilters {
  department?: string | number
  service_lane?: string | number
  state?: string
}

/** Fetch the ordered queue. Blank filters are omitted so the backend applies
 * its defaults (active states, all departments/lanes) instead of empty params. */
export async function getQueue(
  filters: QueueFilters = {},
): Promise<CountedResponse<QueueItem>> {
  const params: Record<string, string> = {}
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== null && value !== '') {
      params[key] = String(value)
    }
  }

  const response = await apiClient.get<CountedResponse<QueueItem>>('/queue/', {
    params: Object.keys(params).length > 0 ? params : undefined,
  })
  return response.data
}
