import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import App from '../App'
import { renderWithProviders } from './testUtils'

const mocks = vi.hoisted(() => ({
  getCsrf: vi.fn(),
  getMe: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
}))

vi.mock('../api/auth', () => mocks)

// The dashboard and queue landing pages now fetch live data. These routing
// tests only care about which page renders, so keep the data queries pending
// (headers render immediately, independent of data) instead of hitting axios.
vi.mock('../api/dashboard', () => ({
  getDashboardStats: vi.fn(() => new Promise(() => {})),
}))
vi.mock('../api/queue', () => ({
  getQueue: vi.fn(() => new Promise(() => {})),
}))
vi.mock('../api/catalog', () => ({
  getDepartments: vi.fn(() => new Promise(() => {})),
  getServiceLanes: vi.fn(() => new Promise(() => {})),
  getProviders: vi.fn(() => new Promise(() => {})),
}))

const ADMIN_USER = { id: 1, username: 'cf_admin', role: 'ADMIN', role_display: 'Admin' }
const PROVIDER_USER = {
  id: 2, username: 'cf_provider_1', role: 'PROVIDER', role_display: 'Doctor / Provider',
}

const UNAUTHENTICATED = {
  isAxiosError: true,
  response: { status: 403, data: { detail: 'Not authenticated' } },
}

describe('routing and auth flow', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getCsrf.mockResolvedValue(undefined)
  })

  it('redirects a dashboard-capable role to the dashboard after login', async () => {
    mocks.getMe.mockRejectedValue(UNAUTHENTICATED)
    mocks.login.mockResolvedValue(ADMIN_USER)
    const user = userEvent.setup()

    renderWithProviders(<App />, { route: '/login' })

    await user.type(await screen.findByLabelText(/username/i), 'cf_admin')
    await user.type(screen.getByLabelText(/password/i), 'careflow-demo-123')
    await user.click(screen.getByRole('button', { name: /^sign in$/i }))

    expect(
      await screen.findByRole('heading', { name: /operations dashboard/i }),
    ).toBeInTheDocument()
  })

  it('redirects a provider to the queue after login', async () => {
    mocks.getMe.mockRejectedValue(UNAUTHENTICATED)
    mocks.login.mockResolvedValue(PROVIDER_USER)
    const user = userEvent.setup()

    renderWithProviders(<App />, { route: '/login' })

    await user.type(await screen.findByLabelText(/username/i), 'cf_provider_1')
    await user.type(screen.getByLabelText(/password/i), 'careflow-demo-123')
    await user.click(screen.getByRole('button', { name: /^sign in$/i }))

    expect(
      await screen.findByRole('heading', { name: /live queue/i }),
    ).toBeInTheDocument()
  })

  it('shows an access-restricted state when a role opens a blocked route', async () => {
    mocks.getMe.mockResolvedValue(PROVIDER_USER)

    renderWithProviders(<App />, { route: '/dashboard' })

    expect(
      await screen.findByRole('heading', { name: /access restricted/i }),
    ).toBeInTheDocument()
  })

  it('lets an allowed role reach a role-gated route directly', async () => {
    mocks.getMe.mockResolvedValue(ADMIN_USER)

    renderWithProviders(<App />, { route: '/dashboard' })

    expect(
      await screen.findByRole('heading', { name: /operations dashboard/i }),
    ).toBeInTheDocument()
  })

  it('keeps queue open to every clinic role, including provider', async () => {
    mocks.getMe.mockResolvedValue(PROVIDER_USER)

    renderWithProviders(<App />, { route: '/queue' })

    expect(
      await screen.findByRole('heading', { name: /live queue/i }),
    ).toBeInTheDocument()
  })

  it('keeps an authenticated session across a fresh mount (refresh simulation)', async () => {
    mocks.getMe.mockResolvedValue(ADMIN_USER)

    renderWithProviders(<App />, { route: '/dashboard' })

    expect(
      await screen.findByRole('heading', { name: /operations dashboard/i }),
    ).toBeInTheDocument()
    // getMe is the source of truth on every boot; a real refresh re-runs it
    // against the still-valid session cookie and lands on the same page.
    expect(mocks.getCsrf).toHaveBeenCalledTimes(1)
    expect(mocks.getMe).toHaveBeenCalledTimes(1)
  })

  it('clears the session and returns to login on sign out', async () => {
    mocks.getMe.mockResolvedValue(ADMIN_USER)
    mocks.logout.mockResolvedValue(undefined)
    const user = userEvent.setup()

    renderWithProviders(<App />, { route: '/dashboard' })

    await screen.findByRole('heading', { name: /operations dashboard/i })
    await user.click(screen.getByRole('button', { name: /sign out/i }))

    expect(
      await screen.findByRole('heading', { name: /staff sign in/i }),
    ).toBeInTheDocument()
    expect(mocks.logout).toHaveBeenCalledOnce()
  })
})
