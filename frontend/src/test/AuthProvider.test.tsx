import { describe, expect, it, vi, beforeEach } from 'vitest'
import { screen } from '@testing-library/react'

import { useAuth } from '../auth/useAuth'
import { renderWithProviders } from './testUtils'

const mocks = vi.hoisted(() => ({
  getCsrf: vi.fn(),
  getMe: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
}))

vi.mock('../api/auth', () => mocks)

function AuthProbe() {
  const { user, isLoading, isAuthenticated } = useAuth()
  if (isLoading) return <p>loading</p>
  return (
    <p>{isAuthenticated ? `signed-in:${user?.username}` : 'anonymous'}</p>
  )
}

describe('AuthProvider', () => {
  beforeEach(() => {
    mocks.getCsrf.mockResolvedValue(undefined)
  })

  it('treats a failed getMe as an anonymous session', async () => {
    mocks.getMe.mockRejectedValue({
      isAxiosError: true,
      response: { status: 403, data: { detail: 'Not authenticated' } },
    })

    renderWithProviders(<AuthProbe />)

    expect(await screen.findByText('anonymous')).toBeInTheDocument()
  })

  it('exposes the user when getMe succeeds', async () => {
    mocks.getMe.mockResolvedValue({
      id: 1,
      username: 'cf_admin',
      role: 'ADMIN',
      role_display: 'Admin',
    })

    renderWithProviders(<AuthProbe />)

    expect(await screen.findByText('signed-in:cf_admin')).toBeInTheDocument()
  })
})
