import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

import { FlowBoardPage } from '../pages/FlowBoardPage'
import { AuthContext } from '../auth/AuthContext'
import type { AuthContextValue } from '../auth/AuthContext'
import { RoleRoute } from '../auth/RoleRoute'
import { canViewFlowBoard } from '../auth/roleAccess'
import type { DiagnosticStep, UserRole } from '../api/types'

const mocks = vi.hoisted(() => ({
  getDiagnosticSteps: vi.fn(),
  advanceDiagnosticStep: vi.fn(),
  getDepartments: vi.fn(),
}))
vi.mock('../api/steps', () => ({
  getDiagnosticSteps: mocks.getDiagnosticSteps,
  advanceDiagnosticStep: mocks.advanceDiagnosticStep,
}))
vi.mock('../api/catalog', () => ({ getDepartments: mocks.getDepartments }))

const STEPS: DiagnosticStep[] = [
  {
    id: 1,
    flow_plan: 1,
    visit: 7,
    visit_code: 'CFV-0007',
    sequence: 1,
    step_type: 'REGISTRATION',
    label: 'Registration',
    department: { id: 1, code: 'ED', name: 'Emergency Desk' },
    status: 'PENDING',
    expected_minutes: 5,
    started_at: null,
    completed_at: null,
  },
  {
    id: 2,
    flow_plan: 1,
    visit: 7,
    visit_code: 'CFV-0007',
    sequence: 2,
    step_type: 'DOCTOR_REVIEW',
    label: 'Doctor Review',
    department: { id: 2, code: 'GEN', name: 'General Medicine' },
    status: 'IN_PROGRESS',
    expected_minutes: 15,
    started_at: '2026-07-04T08:00:00Z',
    completed_at: null,
  },
  {
    id: 3,
    flow_plan: 1,
    visit: 7,
    visit_code: 'CFV-0007',
    sequence: 3,
    step_type: 'IMAGING',
    label: 'Imaging',
    department: { id: 3, code: 'DX', name: 'Diagnostics' },
    status: 'DONE',
    expected_minutes: 20,
    started_at: '2026-07-04T08:10:00Z',
    completed_at: '2026-07-04T08:30:00Z',
  },
]

function makeAuth(role: UserRole): AuthContextValue {
  return {
    user: { id: 1, username: 'u', role, role_display: role },
    isLoading: false,
    isAuthenticated: true,
    login: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }
}

function VisitSentinel() {
  const { id } = useParams()
  return <div>visit-detail-{id}</div>
}

function renderBoard(role: UserRole, gated = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const page = gated ? (
    <RoleRoute allow={canViewFlowBoard}>
      <FlowBoardPage />
    </RoleRoute>
  ) : (
    <FlowBoardPage />
  )
  return render(
    <QueryClientProvider client={client}>
      <AuthContext.Provider value={makeAuth(role)}>
        <MemoryRouter initialEntries={['/flow']}>
          <Routes>
            <Route path="/flow" element={page} />
            <Route path="/visits/:id" element={<VisitSentinel />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
}

describe('FlowBoardPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getDepartments.mockResolvedValue([])
    mocks.getDiagnosticSteps.mockResolvedValue({ count: STEPS.length, results: STEPS })
    mocks.advanceDiagnosticStep.mockResolvedValue({ ...STEPS[0], status: 'IN_PROGRESS' })
  })

  it('fetches and renders diagnostic steps in columns', async () => {
    renderBoard('ADMIN')

    // Wait on a board-only heading (step labels also appear as filter options).
    expect(await screen.findByRole('heading', { name: 'Pending' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'In progress' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Done' })).toBeInTheDocument()
    // Three step cards, each linking to its visit.
    expect(screen.getAllByRole('link', { name: 'CFV-0007' })).toHaveLength(3)
    expect(screen.getByRole('button', { name: /^start$/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^complete$/i })).toBeInTheDocument()
  })

  it('calls getDiagnosticSteps with the selected filter', async () => {
    const user = userEvent.setup()
    renderBoard('ADMIN')

    await screen.findByText('Registration')
    await user.selectOptions(screen.getByLabelText('Status'), 'PENDING')

    await waitFor(() =>
      expect(mocks.getDiagnosticSteps).toHaveBeenCalledWith(
        expect.objectContaining({ status: 'PENDING' }),
      ),
    )
  })

  it('renders an empty state when no steps match', async () => {
    mocks.getDiagnosticSteps.mockResolvedValue({ count: 0, results: [] })
    renderBoard('ADMIN')

    expect(
      await screen.findByText(/no workflow steps match these filters/i),
    ).toBeInTheDocument()
  })

  it('renders an error state with a retry action', async () => {
    mocks.getDiagnosticSteps.mockReset()
    mocks.getDiagnosticSteps.mockRejectedValue(new Error('server down'))
    renderBoard('ADMIN')

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument()
  })

  it('lets an allowed role reach the board through the route guard', async () => {
    renderBoard('DIAGNOSTIC_STAFF', true)

    expect(await screen.findByText('Registration')).toBeInTheDocument()
  })

  it('shows access restricted for front desk on the flow route', async () => {
    renderBoard('FRONT_DESK', true)

    expect(
      await screen.findByRole('heading', { name: /access restricted/i }),
    ).toBeInTheDocument()
  })

  it('advances an allowed step for an admin', async () => {
    const user = userEvent.setup()
    renderBoard('ADMIN')

    await user.click(await screen.findByRole('button', { name: /^start$/i }))

    expect(mocks.advanceDiagnosticStep).toHaveBeenCalledWith(1, 'IN_PROGRESS')
  })

  it('renders an inline error when a step action fails', async () => {
    mocks.advanceDiagnosticStep.mockRejectedValue({
      isAxiosError: true,
      response: { status: 403, data: { detail: 'Your role may not advance this step.' } },
    })
    const user = userEvent.setup()
    renderBoard('ADMIN')

    await user.click(await screen.findByRole('button', { name: /^start$/i }))

    expect(
      await screen.findByText(/your role may not advance this step/i),
    ).toBeInTheDocument()
  })

  it('navigates to the visit from a step card link', async () => {
    const user = userEvent.setup()
    renderBoard('ADMIN')

    await user.click((await screen.findAllByText('CFV-0007'))[0])

    expect(await screen.findByText('visit-detail-7')).toBeInTheDocument()
  })

  it('does not render old placeholder copy', async () => {
    renderBoard('ADMIN')

    await screen.findByRole('heading', { name: 'Pending' })
    expect(screen.queryByText(/step cards arrive/i)).not.toBeInTheDocument()
  })
})
