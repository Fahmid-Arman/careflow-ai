import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

import { VisitsPage } from '../pages/VisitsPage'
import type { Department, ServiceLane, VisitListItem } from '../api/types'

const mocks = vi.hoisted(() => ({
  getVisits: vi.fn(),
  getDepartments: vi.fn(),
  getServiceLanes: vi.fn(),
}))
vi.mock('../api/visits', () => ({ getVisits: mocks.getVisits }))
vi.mock('../api/catalog', () => ({
  getDepartments: mocks.getDepartments,
  getServiceLanes: mocks.getServiceLanes,
}))

const VISITS: VisitListItem[] = [
  {
    id: 7,
    visit_code: 'CFV-0007',
    patient: { id: 1, patient_code: 'CFP-0001', full_name: 'Ayesha Rahman' },
    status: 'WAITING',
    visit_type: 'WALK_IN',
    urgency_hint: 'HIGH',
    risk_flag: true,
    priority_score: 120,
    service_lane: { id: 1, code: 'EMERGENCY_ATTENTION', name: 'Emergency Attention' },
    department: { id: 1, code: 'ED', name: 'Emergency Desk' },
    arrival_time: '2026-07-04T08:00:00Z',
  },
  {
    id: 8,
    visit_code: 'CFV-0008',
    patient: { id: 2, patient_code: 'CFP-0002', full_name: 'Karim Uddin' },
    status: 'REGISTERED',
    visit_type: 'APPOINTMENT',
    urgency_hint: 'LOW',
    risk_flag: false,
    priority_score: 40,
    service_lane: null,
    department: null,
    arrival_time: '2026-07-04T08:10:00Z',
  },
]

const DEPARTMENTS: Department[] = [
  { id: 1, code: 'ED', name: 'Emergency Desk', floor: 1, base_service_minutes: 10, parallel_capacity: 1, is_active: true },
]
const LANES: ServiceLane[] = [
  { id: 1, code: 'EMERGENCY_ATTENTION', name: 'Emergency Attention', base_priority: 100, base_service_minutes: 20, requires_diagnostic_flow: false, default_department: null, is_active: true },
]

function VisitSentinel() {
  const { id } = useParams()
  return <div>visit-detail-{id}</div>
}

function renderVisits() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/visits']}>
        <Routes>
          <Route path="/visits" element={<VisitsPage />} />
          <Route path="/visits/:id" element={<VisitSentinel />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('VisitsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getDepartments.mockResolvedValue(DEPARTMENTS)
    mocks.getServiceLanes.mockResolvedValue(LANES)
    mocks.getVisits.mockResolvedValue({ count: VISITS.length, results: VISITS })
  })

  it('fetches and renders visit rows', async () => {
    renderVisits()

    expect(await screen.findByText('CFV-0007')).toBeInTheDocument()
    expect(screen.getByText('Ayesha Rahman')).toBeInTheDocument()
    expect(screen.getByText('CFV-0008')).toBeInTheDocument()
  })

  it('re-queries with the selected filter value', async () => {
    const user = userEvent.setup()
    renderVisits()

    await screen.findByText('CFV-0007')
    await user.selectOptions(screen.getByLabelText('Status'), 'WAITING')

    await waitFor(() =>
      expect(mocks.getVisits).toHaveBeenCalledWith(
        expect.objectContaining({ status: 'WAITING' }),
      ),
    )
  })

  it('renders an empty state when no visits match', async () => {
    mocks.getVisits.mockResolvedValue({ count: 0, results: [] })
    renderVisits()

    expect(
      await screen.findByText(/no visits match these filters/i),
    ).toBeInTheDocument()
  })

  it('navigates to the visit detail route on row click', async () => {
    const user = userEvent.setup()
    renderVisits()

    await user.click(await screen.findByText('CFV-0007'))

    expect(await screen.findByText('visit-detail-7')).toBeInTheDocument()
  })
})
