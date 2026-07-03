import axios from 'axios'

/** Axios client for the CareFlow AI backend (session-cookie auth + CSRF). */
export const apiClient = axios.create({
  baseURL: '/api/v1',
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
})

export interface ApiError {
  status?: number
  message: string
  fieldErrors?: Record<string, string[]>
  raw?: unknown
}

function isAxiosLikeError(
  error: unknown,
): error is { isAxiosError: boolean; response?: { status: number; data?: unknown }; message?: string } {
  return (
    typeof error === 'object' &&
    error !== null &&
    (error as { isAxiosError?: boolean }).isAxiosError === true
  )
}

/** Normalize any thrown value into a consistent, display-ready shape. */
export function normalizeApiError(error: unknown): ApiError {
  if (isAxiosLikeError(error)) {
    const response = error.response
    if (!response) {
      return {
        message: 'Cannot reach the clinic server. Check your connection.',
        raw: error,
      }
    }

    const { status, data } = response
    const result: ApiError = { status, message: '', raw: error }

    if (typeof data === 'object' && data !== null) {
      const body = data as Record<string, unknown>

      if (typeof body.detail === 'string') {
        result.message = body.detail
      }

      const nonField = body.non_field_errors
      if (Array.isArray(nonField) && nonField.length > 0) {
        result.message = nonField.map(String).join(' ')
      }

      const fieldErrors: Record<string, string[]> = {}
      for (const [key, value] of Object.entries(body)) {
        if (key === 'detail' || key === 'non_field_errors') continue
        if (Array.isArray(value) && value.every((v) => typeof v === 'string')) {
          fieldErrors[key] = value
        }
      }
      if (Object.keys(fieldErrors).length > 0) {
        result.fieldErrors = fieldErrors
        if (!result.message) {
          result.message = 'Please correct the highlighted fields.'
        }
      }
    }

    if (!result.message) {
      if (status === 403) result.message = 'You do not have permission to do that.'
      else if (status === 404) result.message = 'Not found.'
      else result.message = `Request failed (${status}).`
    }
    return result
  }

  return {
    message: 'Something unexpected went wrong.',
    raw: error,
  }
}
