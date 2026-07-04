import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

import { VisitDetailPage } from '../pages/VisitDetailPage'
import { AuthContext } from '../auth/AuthContext'
import type { AuthContextValue } from '../auth/AuthContext'
import type {
  ClassificationResult,
  QueueEntrySummary,
  UserRole,
  VisitDetail,
} from '../api/types'

const mocks = vi.hoisted(() => ({
  getVisit: vi.fn(),
  classifyVisit: vi.fn(),
  recalculatePriority: vi.fn(),
  createWaitEstimate: vi.fn(),
  generateFlowPlan: vi.fn(),
  markVisitWaiting: vi.fn(),
}))
vi.mock('../api/visits', () => mocks)

const BASE_VISIT: VisitDetail = {
  id: 7,
  visit_code: 'CFV-0007',
  patient: { id: 1, patient_code: 'CFP-0001', full_name: 'Ayesha Rahman' },
  status: 'REGISTERED',
  visit_type: 'WALK_IN',
  urgency_hint: 'HIGH',
  risk_flag: false,
  priority_score: 60,
  service_lane: null,
  department: null,
  arrival_time: '2026-07-04T08:00:00Z',
  chief_complaint_text: 'Chest pain',
  assigned_provider: null,
  started_at: null,
  completed_at: null,
  cancelled_at: null,
  created_at: '2026-07-04T08:00:00Z',
  classification: null,
  queue_entry: null,
  wait_estimate: null,
  flow_plan: null,
  overrides: [],
}

const CLASSIFICATION: ClassificationResult = {
  id: 1,
  visit: 7,
  visit_code: 'CFV-0007',
  predicted_lane: { id: 2, code: 'GENERAL_CONSULTATION', name: 'General Consultation' },
  predicted_urgency: 'MEDIUM',
  confidence: 0.82,
  method: 'RULE_BASED',
  model_version: 'v1',
  is_current: true,
  explanation: {
    rule: 'chest_pain',
    matched_terms: ['pain'],
    reason: 'Matched chest pain keywords',
    signals: {},
    adjustments: [],
    note: '',
  },
  created_at: '2026-07-04T08:00:00Z',
}

const ENTRY: QueueEntrySummary = {
  id: 5,
  department: { id: 1, code: 'ED', name: 'Emergency Desk' },
  state: 'QUEUED',
  priority_score: 60,
  enqueued_at: '2026-07-04T08:05:00Z',
}

const CLASSIFIED_VISIT: VisitDetail = { ...BASE_VISIT, classification: CLASSIFICATION }
const QUEUED_VISIT: VisitDetail = {
  ...BASE_VISIT,
  status: 'WAITING',
  queue_entry: ENTRY,
}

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

function renderDetail(role: UserRole) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AuthContext.Provider value={makeAuth(role)}>
        <MemoryRouter initialEntries={['/visits/7']}>
          <Routes>
            <Route path="/visits/:id" element={<VisitDetailPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
}

describe('VisitDetailPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getVisit.mockResolvedValue(BASE_VISIT)
  })

  it('fetches and renders the aggregate sections', async () => {
    renderDetail('ADMIN')

    expect(await screen.findByText('CFV-0007')).toBeInTheDocument()
    expect(screen.getByText('Chief complaint')).toBeInTheDocument()
    expect(screen.getByText('Chest pain')).toBeInTheDocument()
    expect(screen.getByText('Classification')).toBeInTheDocument()
    expect(screen.getByText('Queue & priority')).toBeInTheDocument()
    expect(screen.getByText('Wait estimate')).toBeInTheDocument()
    expect(screen.getByText('Flow plan')).toBeInTheDocument()
  })

  it('shows role-appropriate action buttons for an admin', async () => {
    renderDetail('ADMIN')

    await screen.findByText('CFV-0007')
    expect(screen.getByRole('button', { name: /classify visit/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /recalculate/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /estimate wait/i })).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: /generate flow plan/i }),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /mark waiting/i })).toBeInTheDocument()
  })

  it('hides the classify button from a provider', async () => {
    renderDetail('PROVIDER')

    await screen.findByText('CFV-0007')
    expect(
      screen.queryByRole('button', { name: /classify visit/i }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: /recalculate/i }),
    ).not.toBeInTheDocument()
  })

  it('refetches and shows updated classification after classifying', async () => {
    mocks.getVisit.mockReset()
    mocks.getVisit
      .mockResolvedValueOnce(BASE_VISIT)
      .mockResolvedValue(CLASSIFIED_VISIT)
    mocks.classifyVisit.mockResolvedValue(CLASSIFICATION)
    const user = userEvent.setup()

    renderDetail('ADMIN')
    await user.click(await screen.findByRole('button', { name: /classify visit/i }))

    expect(await screen.findByText('General Consultation')).toBeInTheDocument()
    expect(mocks.classifyVisit).toHaveBeenCalledWith(7)
  })

  it('displays the queue entry after marking waiting', async () => {
    mocks.getVisit.mockReset()
    mocks.getVisit.mockResolvedValueOnce(BASE_VISIT).mockResolvedValue(QUEUED_VISIT)
    mocks.markVisitWaiting.mockResolvedValue({ visit: QUEUED_VISIT, queue_entry: ENTRY })
    const user = userEvent.setup()

    renderDetail('ADMIN')
    await user.click(await screen.findByRole('button', { name: /mark waiting/i }))

    expect(await screen.findByText('Emergency Desk')).toBeInTheDocument()
    expect(mocks.markVisitWaiting).toHaveBeenCalledWith(7)
  })

  it('renders a not-found state on a 404', async () => {
    mocks.getVisit.mockReset()
    mocks.getVisit.mockRejectedValue({
      isAxiosError: true,
      response: { status: 404, data: { detail: 'Not found.' } },
    })

    renderDetail('ADMIN')

    expect(await screen.findByText(/visit not found/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /back to visits/i })).toBeInTheDocument()
  })
})
