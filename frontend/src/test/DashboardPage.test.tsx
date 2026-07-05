import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

import { DashboardPage } from '../pages/DashboardPage'
import { AuthContext } from '../auth/AuthContext'
import type { AuthContextValue } from '../auth/AuthContext'
import { RoleRoute } from '../auth/RoleRoute'
import { canViewDashboard } from '../auth/roleAccess'
import type { DashboardStats, UserRole } from '../api/types'

const mocks = vi.hoisted(() => ({ getDashboardStats: vi.fn() }))
vi.mock('../api/dashboard', () => ({ getDashboardStats: mocks.getDashboardStats }))

const STATS: DashboardStats = {
  date: '2026-07-04',
  summary: {
    visits_today: 12,
    active_visits: 7,
    waiting_visits: 4,
    in_service_visits: 3,
    completed_visits: 5,
    cancelled_visits: 1,
    active_queue_entries: 6,
    emergency_waiting: 2,
    average_estimated_wait_minutes: 18.5,
    average_total_estimated_minutes: 42,
    override_rate_percent: 25,
  },
  by_service_lane: [
    {
      service_lane_id: 1,
      code: 'EMERGENCY_ATTENTION',
      name: 'Emergency Attention',
      active_visits: 3,
      waiting_visits: 2,
      completed_visits: 0,
      average_priority_score: 80,
    },
    {
      service_lane_id: 2,
      code: 'GENERAL_CONSULTATION',
      name: 'General Consultation',
      active_visits: 4,
      waiting_visits: 2,
      completed_visits: 3,
      average_priority_score: 40,
    },
  ],
  by_department: [
    {
      department_id: 1,
      code: 'CARD',
      name: 'Cardiology',
      active_queue_entries: 5,
      waiting_entries: 3,
      in_service_entries: 2,
      parallel_capacity: 2,
      load_ratio: 2.5,
      is_overloaded: true,
    },
    {
      department_id: 2,
      code: 'GEN',
      name: 'General Medicine',
      active_queue_entries: 1,
      waiting_entries: 1,
      in_service_entries: 0,
      parallel_capacity: 3,
      load_ratio: 0.33,
      is_overloaded: false,
    },
  ],
  flow_steps: { pending: 4, in_progress: 2, done: 6, skipped: 1, cancelled: 0 },
  overrides: {
    total_decisions: 8,
    accepted: 6,
    overridden: 2,
    applied: 5,
    override_rate_percent: 25,
    by_type: [{ override_type: 'PRIORITY_SCORE', count: 2 }],
  },
  busiest: {
    department: {
      department_id: 1,
      code: 'CARD',
      name: 'Cardiology',
      active_queue_entries: 5,
    },
    service_lane: {
      service_lane_id: 2,
      code: 'GENERAL_CONSULTATION',
      name: 'General Consultation',
      active_visits: 4,
    },
  },
}

function makeClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false } } })
}

function renderDashboard() {
  return render(
    <QueryClientProvider client={makeClient()}>
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function renderAsRole(role: UserRole) {
  const value: AuthContextValue = {
    user: { id: 1, username: 'u', role, role_display: role },
    isLoading: false,
    isAuthenticated: true,
    login: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }
  return render(
    <QueryClientProvider client={makeClient()}>
      <AuthContext.Provider value={value}>
        <MemoryRouter>
          <RoleRoute allow={canViewDashboard}>
            <DashboardPage />
          </RoleRoute>
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
}

describe('DashboardPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getDashboardStats.mockResolvedValue(STATS)
  })

  it('fetches stats and renders KPI labels and values', async () => {
    renderDashboard()

    expect(
      screen.getByRole('heading', { name: /operations dashboard/i }),
    ).toBeInTheDocument()
    // Wait for the KPI grid (data-dependent) rather than the always-present header.
    expect(await screen.findByText('Visits today')).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
    expect(screen.getByText('Currently waiting')).toBeInTheDocument()
    expect(screen.getByText('Emergency waiting')).toBeInTheDocument()
    expect(screen.getByText('Avg. estimated wait')).toBeInTheDocument()
    expect(screen.getByText('19 min')).toBeInTheDocument()
  })

  it('renders the updated operational subtitle and KPI helper copy', async () => {
    renderDashboard()

    // Wait for a data-gated KPI hint, then assert the always-present subtitle.
    expect(await screen.findByText('Active queue entries')).toBeInTheDocument()
    expect(
      screen.getByText(
        /live operational view of synthetic opd visits, queue pressure, and diagnostic flow/i,
      ),
    ).toBeInTheDocument()
    expect(screen.getByText('Tier-0 attention required')).toBeInTheDocument()
  })

  it('renders the service-lane breakdown', async () => {
    renderDashboard()

    expect(await screen.findByText('Service-lane load')).toBeInTheDocument()
    expect(screen.getByText('Emergency Attention')).toBeInTheDocument()
    expect(screen.getByText('General Consultation')).toBeInTheDocument()
  })

  it('renders department load with an overloaded badge', async () => {
    renderDashboard()

    expect(await screen.findByText('Cardiology')).toBeInTheDocument()
    expect(screen.getByText('Overloaded')).toBeInTheDocument()
    expect(screen.getByText('Nominal')).toBeInTheDocument()
  })

  it('renders an error state with a working retry action', async () => {
    mocks.getDashboardStats.mockReset()
    mocks.getDashboardStats.mockRejectedValue(new Error('server down'))
    const user = userEvent.setup()

    renderDashboard()

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    const retry = screen.getByRole('button', { name: /try again/i })
    mocks.getDashboardStats.mockResolvedValueOnce(STATS)
    await user.click(retry)

    await waitFor(() =>
      expect(mocks.getDashboardStats.mock.calls.length).toBeGreaterThanOrEqual(2),
    )
  })

  it('still shows access restricted when a provider opens the dashboard', async () => {
    renderAsRole('PROVIDER')

    expect(
      await screen.findByRole('heading', { name: /access restricted/i }),
    ).toBeInTheDocument()
    expect(mocks.getDashboardStats).not.toHaveBeenCalled()
  })
})
