import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'

import { Sidebar } from '../components/layout/Sidebar'
import { renderWithProviders } from './testUtils'

const mocks = vi.hoisted(() => ({
  getCsrf: vi.fn(),
  getMe: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
}))

vi.mock('../api/auth', () => mocks)

describe('Sidebar navigation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getCsrf.mockResolvedValue(undefined)
  })

  it('shows the full navigation set for ADMIN', async () => {
    mocks.getMe.mockResolvedValue({
      id: 1, username: 'cf_admin', role: 'ADMIN', role_display: 'Admin',
    })
    renderWithProviders(<Sidebar />)

    expect(await screen.findByRole('link', { name: 'Dashboard' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Queue' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Intake' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Visits' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Flow Board' })).toBeInTheDocument()
  })

  it('hides Dashboard and Intake for PROVIDER', async () => {
    mocks.getMe.mockResolvedValue({
      id: 2, username: 'cf_provider_1', role: 'PROVIDER',
      role_display: 'Doctor / Provider',
    })
    renderWithProviders(<Sidebar />)

    expect(await screen.findByRole('link', { name: 'Queue' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Visits' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Flow Board' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Dashboard' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Intake' })).not.toBeInTheDocument()
  })

  it('shows Dashboard and Flow Board but not Intake for TRIAGE_NURSE', async () => {
    mocks.getMe.mockResolvedValue({
      id: 3, username: 'cf_triage', role: 'TRIAGE_NURSE',
      role_display: 'Triage Nurse',
    })
    renderWithProviders(<Sidebar />)

    expect(await screen.findByRole('link', { name: 'Dashboard' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Flow Board' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Intake' })).not.toBeInTheDocument()
  })

  it('renders the signed-in identity', async () => {
    mocks.getMe.mockResolvedValue({
      id: 1, username: 'cf_admin', role: 'ADMIN', role_display: 'Admin',
    })
    renderWithProviders(<Sidebar />)

    expect(await screen.findByText('cf_admin')).toBeInTheDocument()
    expect(screen.getByText('Admin')).toBeInTheDocument()
  })
})
