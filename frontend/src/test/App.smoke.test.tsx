import { describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'

import App from '../App'
import { renderWithProviders } from './testUtils'

vi.mock('../api/auth', () => ({
  getCsrf: vi.fn().mockResolvedValue(undefined),
  getMe: vi.fn().mockRejectedValue({
    isAxiosError: true,
    response: { status: 403, data: { detail: 'Not authenticated' } },
  }),
  login: vi.fn(),
  logout: vi.fn(),
}))

describe('App', () => {
  it('shows the login page for an unauthenticated user', async () => {
    renderWithProviders(<App />, { route: '/' })

    expect(
      await screen.findByRole('heading', { name: /^sign in$/i }),
    ).toBeInTheDocument()
    expect(screen.getByLabelText(/username/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
    // The product login must not expose demo credentials.
    expect(screen.queryByText(/careflow-demo-123/i)).not.toBeInTheDocument()
  })
})
