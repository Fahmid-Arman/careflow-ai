import { describe, expect, it } from 'vitest'

import { normalizeApiError } from '../api/client'

function axiosError(status: number, data: unknown) {
  return { isAxiosError: true, response: { status, data } }
}

describe('normalizeApiError', () => {
  it('uses the DRF detail message', () => {
    const error = normalizeApiError(
      axiosError(403, { detail: 'You do not have permission.' }),
    )
    expect(error.status).toBe(403)
    expect(error.message).toBe('You do not have permission.')
  })

  it('joins non_field_errors into the message', () => {
    const error = normalizeApiError(
      axiosError(400, { non_field_errors: ['Invalid username or password.'] }),
    )
    expect(error.message).toBe('Invalid username or password.')
  })

  it('collects field errors', () => {
    const error = normalizeApiError(
      axiosError(400, {
        full_name: ['This field may not be blank.'],
        age: ['Ensure this value is greater than or equal to 1.'],
      }),
    )
    expect(error.fieldErrors).toEqual({
      full_name: ['This field may not be blank.'],
      age: ['Ensure this value is greater than or equal to 1.'],
    })
    expect(error.message).toBe('Please correct the highlighted fields.')
  })

  it('handles network errors without a response', () => {
    const error = normalizeApiError({ isAxiosError: true, message: 'Network Error' })
    expect(error.status).toBeUndefined()
    expect(error.message).toMatch(/cannot reach/i)
  })

  it('handles completely unknown errors', () => {
    const error = normalizeApiError(new Error('boom'))
    expect(error.message).toMatch(/unexpected/i)
  })

  it('falls back to a status message when the body is empty', () => {
    const error = normalizeApiError(axiosError(404, {}))
    expect(error.message).toBe('Not found.')
  })
})
