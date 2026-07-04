import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { getDepartments, getProviders, getServiceLanes } from '../../api/catalog'
import { createVisit } from '../../api/visits'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { FormError } from '../../components/ui/FormError'
import { Select } from '../../components/ui/Select'
import { Textarea } from '../../components/ui/Textarea'
import { URGENCY_OPTIONS, VISIT_TYPE_OPTIONS } from '../visits/visitMeta'
import type { UrgencyHint, VisitDetail, VisitType } from '../../api/types'

const CATALOG_STALE_MS = 5 * 60_000

interface VisitCreateFormProps {
  patientId: number
  onCreated: (visit: VisitDetail) => void
}

export function VisitCreateForm({ patientId, onCreated }: VisitCreateFormProps) {
  const queryClient = useQueryClient()
  const [visitType, setVisitType] = useState<VisitType>('WALK_IN')
  const [complaint, setComplaint] = useState('')
  const [urgency, setUrgency] = useState<UrgencyHint>('UNKNOWN')
  const [riskFlag, setRiskFlag] = useState(false)
  const [serviceLane, setServiceLane] = useState('')
  const [department, setDepartment] = useState('')
  const [provider, setProvider] = useState('')

  const departments = useQuery({
    queryKey: ['departments'],
    queryFn: getDepartments,
    staleTime: CATALOG_STALE_MS,
  })
  const serviceLanes = useQuery({
    queryKey: ['service-lanes'],
    queryFn: getServiceLanes,
    staleTime: CATALOG_STALE_MS,
  })
  const providers = useQuery({
    queryKey: ['providers'],
    queryFn: getProviders,
    staleTime: CATALOG_STALE_MS,
  })

  const mutation = useMutation({
    mutationFn: () =>
      createVisit({
        patient: patientId,
        visit_type: visitType,
        chief_complaint_text: complaint.trim(),
        urgency_hint: urgency,
        risk_flag: riskFlag,
        service_lane: serviceLane ? Number(serviceLane) : null,
        department: department ? Number(department) : null,
        assigned_provider: provider ? Number(provider) : null,
      }),
    onSuccess: (visit) => {
      queryClient.invalidateQueries({ queryKey: ['visits'] })
      onCreated(visit)
    },
  })

  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault()
        mutation.mutate()
      }}
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Visit type" htmlFor="visit-type">
          <Select
            id="visit-type"
            value={visitType}
            onChange={(event) => setVisitType(event.target.value as VisitType)}
          >
            {VISIT_TYPE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Urgency hint" htmlFor="visit-urgency">
          <Select
            id="visit-urgency"
            value={urgency}
            onChange={(event) => setUrgency(event.target.value as UrgencyHint)}
          >
            {URGENCY_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <Field label="Chief complaint" htmlFor="visit-complaint">
        <Textarea
          id="visit-complaint"
          required
          placeholder="Describe the presenting complaint"
          value={complaint}
          onChange={(event) => setComplaint(event.target.value)}
        />
      </Field>

      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Service lane (optional)" htmlFor="visit-service-lane">
          <Select
            id="visit-service-lane"
            value={serviceLane}
            onChange={(event) => setServiceLane(event.target.value)}
          >
            <option value="">Auto / classify later</option>
            {(serviceLanes.data ?? []).map((lane) => (
              <option key={lane.id} value={String(lane.id)}>
                {lane.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Department (optional)" htmlFor="visit-department">
          <Select
            id="visit-department"
            value={department}
            onChange={(event) => setDepartment(event.target.value)}
          >
            <option value="">Unassigned</option>
            {(departments.data ?? []).map((dept) => (
              <option key={dept.id} value={String(dept.id)}>
                {dept.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Provider (optional)" htmlFor="visit-provider">
          <Select
            id="visit-provider"
            value={provider}
            onChange={(event) => setProvider(event.target.value)}
          >
            <option value="">Unassigned</option>
            {(providers.data ?? []).map((item) => (
              <option key={item.id} value={String(item.id)}>
                {item.display_name}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <label className="flex items-center gap-2 text-sm text-ink">
        <input
          type="checkbox"
          checked={riskFlag}
          onChange={(event) => setRiskFlag(event.target.checked)}
          className="h-4 w-4 rounded border-border-strong text-terracotta focus:ring-terracotta/25"
        />
        Flag this visit as elevated clinical risk
      </label>

      <FormError error={mutation.error} />

      <Button type="submit" disabled={mutation.isPending}>
        {mutation.isPending ? 'Creating visit…' : 'Create visit'}
      </Button>
    </form>
  )
}
