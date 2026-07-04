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

  it('renders demo credential roles and the synthetic-data note', async () => {
    renderWithProviders(<LoginPage />, { route: '/login' })

    expect(await screen.findByText('Admin')).toBeInTheDocument()
    expect(screen.getByText('Front Desk')).toBeInTheDocument()
    expect(screen.getByText('Triage Nurse')).toBeInTheDocument()
    expect(screen.getByText('Provider')).toBeInTheDocument()
    expect(screen.getByText('Diagnostic Staff')).toBeInTheDocument()
    expect(
      screen.getByText(/synthetic and for workflow simulation only/i),
    ).toBeInTheDocument()
  })

  it('fills the username and password when a demo credential is clicked', async () => {
    const user = userEvent.setup()
    renderWithProviders(<LoginPage />, { route: '/login' })

    await user.click(await screen.findByText('Admin'))

    expect(screen.getByLabelText(/username/i)).toHaveValue('cf_admin')
    expect(screen.getByLabelText(/password/i)).toHaveValue('careflow-demo-123')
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

    await user.type(await screen.findByLabelText(/username/i), 'cf_admin')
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

    await user.type(await screen.findByLabelText(/username/i), 'cf_admin')
    await user.type(screen.getByLabelText(/password/i), 'careflow-demo-123')
    await user.click(screen.getByRole('button', { name: /^sign in$/i }))

    expect(screen.getByRole('button', { name: /signing in/i })).toBeDisabled()
  })
})
