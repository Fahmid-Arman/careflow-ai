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

  it('shows the clean role label and not the raw username for ADMIN', async () => {
    mocks.getMe.mockResolvedValue({
      id: 1, username: 'cf_admin', role: 'ADMIN', role_display: 'Admin',
    })
    renderWithProviders(<Sidebar />)

    expect(await screen.findByText('Admin')).toBeInTheDocument()
    expect(screen.queryByText('cf_admin')).not.toBeInTheDocument()
  })

  it('shows "Doctor" and hides the username for PROVIDER', async () => {
    mocks.getMe.mockResolvedValue({
      id: 2, username: 'cf_provider_1', role: 'PROVIDER',
      role_display: 'Doctor / Provider',
    })
    renderWithProviders(<Sidebar />)

    expect(await screen.findByText('Doctor')).toBeInTheDocument()
    expect(screen.queryByText('cf_provider_1')).not.toBeInTheDocument()
  })

  it('shows "Diagnostics" for DIAGNOSTIC_STAFF', async () => {
    mocks.getMe.mockResolvedValue({
      id: 4, username: 'cf_diagnostic', role: 'DIAGNOSTIC_STAFF',
      role_display: 'Diagnostic Staff',
    })
    renderWithProviders(<Sidebar />)

    expect(await screen.findByText('Diagnostics')).toBeInTheDocument()
    expect(screen.queryByText('cf_diagnostic')).not.toBeInTheDocument()
  })
})
