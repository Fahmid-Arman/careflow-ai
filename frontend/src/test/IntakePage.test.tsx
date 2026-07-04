import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

import { IntakePage } from '../pages/IntakePage'
import { AuthContext } from '../auth/AuthContext'
import type { AuthContextValue } from '../auth/AuthContext'
import { RoleRoute } from '../auth/RoleRoute'
import { canUseIntake } from '../auth/roleAccess'
import type {
  ClassificationResult,
  PatientListItem,
  QueueEntrySummary,
  UserRole,
  VisitDetail,
} from '../api/types'

const mocks = vi.hoisted(() => ({
  getPatients: vi.fn(),
  createPatient: vi.fn(),
  createVisit: vi.fn(),
  classifyVisit: vi.fn(),
  markVisitWaiting: vi.fn(),
  getDepartments: vi.fn(),
  getServiceLanes: vi.fn(),
  getProviders: vi.fn(),
}))
vi.mock('../api/patients', () => ({
  getPatients: mocks.getPatients,
  createPatient: mocks.createPatient,
}))
vi.mock('../api/visits', () => ({
  createVisit: mocks.createVisit,
  classifyVisit: mocks.classifyVisit,
  markVisitWaiting: mocks.markVisitWaiting,
}))
vi.mock('../api/catalog', () => ({
  getDepartments: mocks.getDepartments,
  getServiceLanes: mocks.getServiceLanes,
  getProviders: mocks.getProviders,
}))

const PATIENT: PatientListItem = {
  id: 1,
  patient_code: 'CFP-0001',
  full_name: 'Ayesha Rahman',
  age: 34,
  sex: 'FEMALE',
  phone: '',
  risk_flag: false,
  is_synthetic: true,
  created_at: '2026-07-04T08:00:00Z',
}

const CREATED_PATIENT: PatientListItem = {
  ...PATIENT,
  id: 2,
  patient_code: 'CFP-0002',
  full_name: 'New Person',
  age: 30,
}

const VISIT: VisitDetail = {
  id: 7,
  visit_code: 'CFV-0007',
  patient: { id: 1, patient_code: 'CFP-0001', full_name: 'Ayesha Rahman' },
  status: 'REGISTERED',
  visit_type: 'WALK_IN',
  urgency_hint: 'UNKNOWN',
  risk_flag: false,
  priority_score: 0,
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
  priority_score: 0,
  enqueued_at: '2026-07-04T08:05:00Z',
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

function makeClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false } } })
}

function renderIntake(role: UserRole) {
  return render(
    <QueryClientProvider client={makeClient()}>
      <AuthContext.Provider value={makeAuth(role)}>
        <MemoryRouter>
          <IntakePage />
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
}

async function selectExistingPatient(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('Search patients'), 'Ayesha')
  await user.click(screen.getByRole('button', { name: /^search$/i }))
  await user.click(await screen.findByText('Ayesha Rahman'))
}

async function createVisitStep(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText(/chief complaint/i), 'Chest pain')
  await user.click(screen.getByRole('button', { name: /create visit/i }))
}

describe('IntakePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.getDepartments.mockResolvedValue([])
    mocks.getServiceLanes.mockResolvedValue([])
    mocks.getProviders.mockResolvedValue([])
    mocks.getPatients.mockResolvedValue({ count: 1, results: [PATIENT] })
    mocks.createPatient.mockResolvedValue(CREATED_PATIENT)
    mocks.createVisit.mockResolvedValue(VISIT)
    mocks.classifyVisit.mockResolvedValue(CLASSIFICATION)
    mocks.markVisitWaiting.mockResolvedValue({ visit: VISIT, queue_entry: ENTRY })
  })

  it('renders the patient search and workflow sections', () => {
    renderIntake('FRONT_DESK')

    expect(
      screen.getByRole('heading', { name: /patient intake/i }),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Search patients')).toBeInTheDocument()
    expect(screen.getByText(/or register a new patient/i)).toBeInTheDocument()
    expect(screen.getByText('Visit details')).toBeInTheDocument()
    expect(screen.getByText('Classification')).toBeInTheDocument()
    expect(screen.getByText('Queue entry')).toBeInTheDocument()
  })

  it('renders matching patients from a search', async () => {
    const user = userEvent.setup()
    renderIntake('FRONT_DESK')

    await user.type(screen.getByLabelText('Search patients'), 'Ayesha')
    await user.click(screen.getByRole('button', { name: /^search$/i }))

    expect(await screen.findByText('Ayesha Rahman')).toBeInTheDocument()
  })

  it('creates a patient with the form payload', async () => {
    const user = userEvent.setup()
    renderIntake('FRONT_DESK')

    await user.type(screen.getByLabelText(/full name/i), 'New Person')
    await user.type(screen.getByLabelText(/age/i), '30')
    await user.click(screen.getByRole('button', { name: /register patient/i }))

    expect(mocks.createPatient).toHaveBeenCalledWith(
      expect.objectContaining({ full_name: 'New Person', age: 30 }),
    )
  })

  it('creates a visit for the selected patient', async () => {
    const user = userEvent.setup()
    renderIntake('FRONT_DESK')

    await selectExistingPatient(user)
    await createVisitStep(user)

    expect(mocks.createVisit).toHaveBeenCalledWith(
      expect.objectContaining({
        patient: 1,
        visit_type: 'WALK_IN',
        chief_complaint_text: 'Chest pain',
      }),
    )
  })

  it('classifies the visit and renders the result', async () => {
    const user = userEvent.setup()
    renderIntake('FRONT_DESK')

    await selectExistingPatient(user)
    await createVisitStep(user)
    await user.click(await screen.findByRole('button', { name: /classify visit/i }))

    expect(await screen.findByText('General Consultation')).toBeInTheDocument()
  })

  it('marks the visit waiting and shows the queue link', async () => {
    const user = userEvent.setup()
    renderIntake('FRONT_DESK')

    await selectExistingPatient(user)
    await createVisitStep(user)
    await user.click(await screen.findByRole('button', { name: /mark waiting/i }))

    expect(
      await screen.findByRole('link', { name: /view live queue/i }),
    ).toBeInTheDocument()
  })

  it('shows access restricted when a provider opens intake', async () => {
    render(
      <QueryClientProvider client={makeClient()}>
        <AuthContext.Provider value={makeAuth('PROVIDER')}>
          <MemoryRouter>
            <RoleRoute allow={canUseIntake}>
              <IntakePage />
            </RoleRoute>
          </MemoryRouter>
        </AuthContext.Provider>
      </QueryClientProvider>,
    )

    expect(
      await screen.findByRole('heading', { name: /access restricted/i }),
    ).toBeInTheDocument()
  })
})
