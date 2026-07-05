import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

import { OverrideHistoryPanel } from '../features/visits/OverrideHistoryPanel'
import type { StaffOverride, UserRole } from '../api/types'

const mocks = vi.hoisted(() => ({
  getOverrides: vi.fn(),
  createOverride: vi.fn(),
}))
vi.mock('../api/visits', () => ({
  getOverrides: mocks.getOverrides,
  createOverride: mocks.createOverride,
}))

const OVERRIDE: StaffOverride = {
  id: 1,
  visit: 7,
  visit_code: 'CFV-0007',
  override_type: 'PRIORITY_SCORE',
  decision_type: 'OVERRIDE_RECOMMENDATION',
  system_recommendation: { priority_score: 45 },
  staff_decision: { priority_score: 80 },
  reason: 'Patient deteriorating',
  applied: true,
  applied_at: '2026-07-04T09:00:00Z',
  staff: { id: 1, username: 'cf_admin' },
  related_classification: null,
  related_wait_estimate: null,
  related_flow_plan: null,
  related_step: null,
  created_at: '2026-07-04T09:00:00Z',
}

function renderPanel(role: UserRole) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <OverrideHistoryPanel visitId={7} role={role} />
    </QueryClientProvider>,
  )
}

async function openAndFillModal(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole('button', { name: /record override/i }))
  await user.type(screen.getByLabelText('System recommendation'), 'lane general')
  await user.type(screen.getByLabelText('Your decision'), 'lane emergency')
  await user.type(screen.getByLabelText(/reason/i), 'Patient deteriorating')
}

describe('OverrideHistoryPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getOverrides.mockResolvedValue({ count: 1, results: [OVERRIDE] })
    mocks.createOverride.mockResolvedValue(OVERRIDE)
  })

  it('renders override history', async () => {
    renderPanel('ADMIN')

    expect(await screen.findByText('Patient deteriorating')).toBeInTheDocument()
    expect(screen.getByText('Priority score')).toBeInTheDocument()
  })

  it('renders an empty state when there are no overrides', async () => {
    mocks.getOverrides.mockResolvedValue({ count: 0, results: [] })
    renderPanel('ADMIN')

    expect(
      await screen.findByText(/no staff overrides recorded for this visit/i),
    ).toBeInTheDocument()
  })

  it('shows the record override action for a role with an allowed type', async () => {
    renderPanel('ADMIN')

    expect(
      await screen.findByRole('button', { name: /record override/i }),
    ).toBeInTheDocument()
  })

  it('filters override type options by role', async () => {
    const user = userEvent.setup()
    renderPanel('PROVIDER')

    await user.click(await screen.findByRole('button', { name: /record override/i }))
    const dialog = screen.getByRole('dialog')

    expect(within(dialog).getByRole('option', { name: 'Flow plan' })).toBeInTheDocument()
    expect(within(dialog).getByRole('option', { name: 'Step status' })).toBeInTheDocument()
    expect(
      within(dialog).queryByRole('option', { name: 'Lane classification' }),
    ).not.toBeInTheDocument()
  })

  it('submits createOverride with the required payload', async () => {
    const user = userEvent.setup()
    renderPanel('ADMIN')

    await screen.findByText('Patient deteriorating')
    await openAndFillModal(user)
    const dialog = screen.getByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: /record override/i }))

    expect(mocks.createOverride).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        override_type: 'LANE_CLASSIFICATION',
        decision_type: 'ACCEPT_RECOMMENDATION',
        reason: 'Patient deteriorating',
        system_recommendation: { note: 'lane general' },
        staff_decision: { note: 'lane emergency' },
      }),
    )
  })

  it('renders a field error when create returns a 400', async () => {
    mocks.createOverride.mockRejectedValue({
      isAxiosError: true,
      response: { status: 400, data: { reason: ['This field is required.'] } },
    })
    const user = userEvent.setup()
    renderPanel('ADMIN')

    await screen.findByText('Patient deteriorating')
    await openAndFillModal(user)
    const dialog = screen.getByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: /record override/i }))

    expect(
      await screen.findByText(/this field is required/i),
    ).toBeInTheDocument()
  })

  it('refreshes the history after a successful create', async () => {
    mocks.getOverrides
      .mockResolvedValueOnce({ count: 0, results: [] })
      .mockResolvedValue({ count: 1, results: [OVERRIDE] })
    const user = userEvent.setup()
    renderPanel('ADMIN')

    expect(
      await screen.findByText(/no staff overrides recorded/i),
    ).toBeInTheDocument()
    await openAndFillModal(user)
    const dialog = screen.getByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: /record override/i }))

    expect(await screen.findByText('Patient deteriorating')).toBeInTheDocument()
  })
})
