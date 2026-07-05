import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { LoginPage } from '../pages/LoginPage'
import { renderWithProviders } from './testUtils'

const mocks = vi.hoisted(() => ({
  getCsrf: vi.fn(),
  getMe: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
}))

vi.mock('../api/auth', () => mocks)

describe('LoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getCsrf.mockResolvedValue(undefined)
    mocks.getMe.mockRejectedValue({
      isAxiosError: true,
      response: { status: 403, data: { detail: 'Not authenticated' } },
    })
  })

  it('renders a product-style login without demo credentials', async () => {
    renderWithProviders(<LoginPage />, { route: '/login' })

    expect(
      await screen.findByText(
        /ai-assisted opd queue and diagnostic workflow operations/i,
      ),
    ).toBeInTheDocument()
    expect(screen.getByText(/staff access only/i)).toBeInTheDocument()
    expect(
      screen.getByText(/synthetic environment for clinic workflow simulation/i),
    ).toBeInTheDocument()

    // No demo usernames or shared password should be exposed in the product UI.
    expect(screen.queryByText(/cf_admin/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/careflow-demo-123/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/demo credentials/i)).not.toBeInTheDocument()
  })

  it('toggles the password field visibility', async () => {
    const user = userEvent.setup()
    renderWithProviders(<LoginPage />, { route: '/login' })

    const passwordInput = await screen.findByLabelText(/password/i)
    expect(passwordInput).toHaveAttribute('type', 'password')

    await user.click(screen.getByRole('button', { name: /show/i }))
    expect(passwordInput).toHaveAttribute('type', 'text')

    await user.click(screen.getByRole('button', { name: /hide/i }))
    expect(passwordInput).toHaveAttribute('type', 'password')
  })

  it('shows an error message on failed login', async () => {
    mocks.login.mockRejectedValue({
      isAxiosError: true,
      response: { status: 400, data: { non_field_errors: ['Invalid username or password.'] } },
    })
    const user = userEvent.setup()
    renderWithProviders(<LoginPage />, { route: '/login' })

    await user.type(await screen.findByLabelText(/username/i), 'staff_user')
    await user.type(screen.getByLabelText(/password/i), 'wrong-password')
    await user.click(screen.getByRole('button', { name: /^sign in$/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /invalid username or password/i,
    )
  })

  it('disables the submit button while the login request is pending', async () => {
    mocks.login.mockImplementation(() => new Promise(() => {}))
    const user = userEvent.setup()
    renderWithProviders(<LoginPage />, { route: '/login' })

    await user.type(await screen.findByLabelText(/username/i), 'staff_user')
    await user.type(screen.getByLabelText(/password/i), 'a-password')
    await user.click(screen.getByRole('button', { name: /^sign in$/i }))

    expect(screen.getByRole('button', { name: /signing in/i })).toBeDisabled()
  })
})
