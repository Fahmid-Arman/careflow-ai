import { useState } from 'react'
import type { ReactNode } from 'react'

import { useAuth } from '../auth/useAuth'
import { canUseIntake } from '../auth/roleAccess'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PatientSearchCard } from '../features/intake/PatientSearchCard'
import { PatientCreateForm } from '../features/intake/PatientCreateForm'
import { VisitCreateForm } from '../features/intake/VisitCreateForm'
import { IntakeClassifyStep } from '../features/intake/IntakeClassifyStep'
import { IntakeQueueStep } from '../features/intake/IntakeQueueStep'
import { VisitStatusBadge } from '../features/visits/VisitStatusBadge'
import type {
  ClassificationResult,
  PatientListItem,
  QueueEntrySummary,
  VisitDetail,
} from '../api/types'

function StepCard({
  step,
  title,
  subtitle,
  children,
}: {
  step: number
  title: string
  subtitle: string
  children: ReactNode
}) {
  return (
    <Card>
      <div className="flex items-start gap-3">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-terracotta-tint font-serif text-sm font-semibold text-terracotta-hover">
          {step}
        </span>
        <div className="flex-1">
          <h2 className="font-serif text-lg font-medium text-ink">{title}</h2>
          <p className="mt-0.5 mb-4 text-sm text-ink-muted">{subtitle}</p>
          {children}
        </div>
      </div>
    </Card>
  )
}

function LockedNote({ children }: { children: ReactNode }) {
  return <p className="text-sm text-ink-faint">{children}</p>
}

export function IntakePage() {
  const { user } = useAuth()
  const [patient, setPatient] = useState<PatientListItem | null>(null)
  const [visit, setVisit] = useState<VisitDetail | null>(null)
  const [classification, setClassification] = useState<ClassificationResult | null>(
    null,
  )
  const [queueEntry, setQueueEntry] = useState<QueueEntrySummary | null>(null)

  if (!user) return null
  const role = user.role
  const canCreate = canUseIntake(role)

  function resetPatient() {
    setPatient(null)
    setVisit(null)
    setClassification(null)
    setQueueEntry(null)
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-2xl font-semibold text-ink">Patient Intake</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Register a synthetic patient visit and route it into the clinic workflow.
        </p>
      </div>

      <StepCard
        step={1}
        title="Patient"
        subtitle="Search for an existing synthetic patient or register a new one."
      >
        {patient ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-sage/40 bg-sage-tint px-4 py-3">
            <div>
              <p className="text-sm font-medium text-ink">{patient.full_name}</p>
              <p className="text-xs text-ink-muted">
                {patient.patient_code} · age {patient.age}
                {patient.risk_flag ? ' · risk flag' : ''}
              </p>
            </div>
            <Button variant="ghost" size="sm" onClick={resetPatient}>
              Change patient
            </Button>
          </div>
        ) : (
          <div className="space-y-5">
            <PatientSearchCard onSelect={setPatient} />
            {canCreate ? (
              <div className="border-t border-border pt-5">
                <p className="mb-3 text-sm font-medium text-ink">
                  Or register a new patient
                </p>
                <PatientCreateForm onCreated={setPatient} />
              </div>
            ) : (
              <LockedNote>Your role cannot register new patients.</LockedNote>
            )}
          </div>
        )}
      </StepCard>

      <StepCard
        step={2}
        title="Visit details"
        subtitle="Create the OPD visit for the selected patient."
      >
        {!patient ? (
          <LockedNote>Select or register a patient first.</LockedNote>
        ) : visit ? (
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-parchment/60 px-4 py-3">
            <span className="font-medium text-ink">{visit.visit_code}</span>
            <VisitStatusBadge status={visit.status} />
            <span className="text-sm text-ink-muted">{visit.chief_complaint_text}</span>
          </div>
        ) : canCreate ? (
          <VisitCreateForm patientId={patient.id} onCreated={setVisit} />
        ) : (
          <LockedNote>Your role cannot create visits.</LockedNote>
        )}
      </StepCard>

      <StepCard
        step={3}
        title="Classification"
        subtitle="Run service-lane classification for the new visit."
      >
        {visit ? (
          <IntakeClassifyStep
            visitId={visit.id}
            role={role}
            classification={classification}
            onClassified={setClassification}
          />
        ) : (
          <LockedNote>Create the visit first.</LockedNote>
        )}
      </StepCard>

      <StepCard
        step={4}
        title="Queue entry"
        subtitle="Send the visit into the waiting queue."
      >
        {visit ? (
          <IntakeQueueStep
            visitId={visit.id}
            role={role}
            queueEntry={queueEntry}
            onMarkedWaiting={setQueueEntry}
          />
        ) : (
          <LockedNote>Create the visit first.</LockedNote>
        )}
      </StepCard>
    </div>
  )
}
