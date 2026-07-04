import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom'
import {
  QueryClient,
  QueryClientProvider,
  focusManager,
} from '@tanstack/react-query'

import { QueuePage } from '../pages/QueuePage'
import { QUEUE_REFRESH_MS } from '../features/queue/queueMeta'
import type { Department, QueueItem, ServiceLane } from '../api/types'

const mocks = vi.hoisted(() => ({
  getQueue: vi.fn(),
  getDepartments: vi.fn(),
  getServiceLanes: vi.fn(),
}))
vi.mock('../api/queue', () => ({ getQueue: mocks.getQueue }))
vi.mock('../api/catalog', () => ({
  getDepartments: mocks.getDepartments,
  getServiceLanes: mocks.getServiceLanes,
}))

const QUEUE_ITEMS: QueueItem[] = [
  {
    queue_entry: 10,
    visit: 42,
    visit_code: 'CF-V-0042',
    patient_code: 'CF-P-0042',
    department: { id: 1, code: 'CARD', name: 'Cardiology' },
    service_lane: { id: 1, code: 'EMERGENCY_ATTENTION', name: 'Emergency Attention' },
    state: 'QUEUED',
    priority_score: 90,
    tier: 0,
    breakdown: {},
    enqueued_at: '2026-07-04T08:00:00Z',
  },
  {
    queue_entry: 11,
    visit: 43,
    visit_code: 'CF-V-0043',
    patient_code: 'CF-P-0043',
    department: { id: 2, code: 'GEN', name: 'General Medicine' },
    service_lane: { id: 2, code: 'GENERAL_CONSULTATION', name: 'General Consultation' },
    state: 'IN_SERVICE',
    priority_score: 40,
    tier: 1,
    breakdown: {},
    enqueued_at: '2026-07-04T08:05:00Z',
  },
]

const DEPARTMENTS: Department[] = [
  {
    id: 1,
    code: 'CARD',
    name: 'Cardiology',
    floor: 2,
    base_service_minutes: 15,
    parallel_capacity: 2,
    is_active: true,
  },
  {
    id: 2,
    code: 'GEN',
    name: 'General Medicine',
    floor: 1,
    base_service_minutes: 12,
    parallel_capacity: 3,
    is_active: true,
  },
]

const LANES: ServiceLane[] = [
  {
    id: 1,
    code: 'EMERGENCY_ATTENTION',
    name: 'Emergency Attention',
    base_priority: 100,
    base_service_minutes: 20,
    requires_diagnostic_flow: false,
    default_department: null,
    is_active: true,
  },
  {
    id: 2,
    code: 'GENERAL_CONSULTATION',
    name: 'General Consultation',
    base_priority: 50,
    base_service_minutes: 12,
    requires_diagnostic_flow: false,
    default_department: null,
    is_active: true,
  },
]

function VisitSentinel() {
  const { id } = useParams()
  return <div>visit-detail-{id}</div>
}

function renderQueue() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/queue']}>
        <Routes>
          <Route path="/queue" element={<QueuePage />} />
          <Route path="/visits/:id" element={<VisitSentinel />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('QueuePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getDepartments.mockResolvedValue(DEPARTMENTS)
    mocks.getServiceLanes.mockResolvedValue(LANES)
    mocks.getQueue.mockResolvedValue({ count: QUEUE_ITEMS.length, results: QUEUE_ITEMS })
  })

  it('fetches and renders queue rows', async () => {
    renderQueue()

    expect(await screen.findByText('CF-V-0042')).toBeInTheDocument()
    expect(screen.getByText('CF-P-0042')).toBeInTheDocument()
    expect(screen.getByText('CF-V-0043')).toBeInTheDocument()
  })

  it('renders department and service-lane filter options', async () => {
    renderQueue()

    expect(
      await screen.findByRole('option', { name: 'Cardiology' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'General Medicine' })).toBeInTheDocument()
    expect(
      screen.getByRole('option', { name: 'Emergency Attention' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('option', { name: 'General Consultation' }),
    ).toBeInTheDocument()
  })

  it('re-queries with the selected filter value', async () => {
    const user = userEvent.setup()
    renderQueue()

    await screen.findByText('CF-V-0042')
    await user.selectOptions(screen.getByLabelText('Department'), '1')

    await waitFor(() =>
      expect(mocks.getQueue).toHaveBeenCalledWith(
        expect.objectContaining({ department: '1' }),
      ),
    )
  })

  it('renders an empty state when no entries match', async () => {
    mocks.getQueue.mockResolvedValue({ count: 0, results: [] })
    renderQueue()

    expect(
      await screen.findByText(/no active queue entries match these filters/i),
    ).toBeInTheDocument()
  })

  it('navigates to the visit detail route on row click', async () => {
    const user = userEvent.setup()
    renderQueue()

    await user.click(await screen.findByText('CF-V-0042'))

    expect(await screen.findByText('visit-detail-42')).toBeInTheDocument()
  })

  it('re-fetches the queue on the auto-refresh interval', async () => {
    vi.useFakeTimers()
    focusManager.setFocused(true)
    try {
      renderQueue()
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0)
      })
      const initialCalls = mocks.getQueue.mock.calls.length
      expect(initialCalls).toBeGreaterThanOrEqual(1)

      await act(async () => {
        await vi.advanceTimersByTimeAsync(QUEUE_REFRESH_MS + 100)
      })
      expect(mocks.getQueue.mock.calls.length).toBeGreaterThan(initialCalls)
    } finally {
      focusManager.setFocused(undefined)
      vi.useRealTimers()
    }
  })
})
