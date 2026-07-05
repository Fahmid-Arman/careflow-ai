import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { createOverride } from '../../api/visits'
import { availableOverrideTypes } from '../../auth/roleAccess'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { FormError } from '../../components/ui/FormError'
import { Input } from '../../components/ui/Input'
import { Modal } from '../../components/ui/Modal'
import { Select } from '../../components/ui/Select'
import { Textarea } from '../../components/ui/Textarea'
import { overrideTypeLabel } from './overrideMeta'
import type { OverrideType, UserRole } from '../../api/types'

interface OverrideCreateModalProps {
  visitId: number
  role: UserRole
  open: boolean
  onClose: () => void
}

export function OverrideCreateModal({
  visitId,
  role,
  open,
  onClose,
}: OverrideCreateModalProps) {
  const queryClient = useQueryClient()
  const types = availableOverrideTypes(role)
  const [overrideType, setOverrideType] = useState<OverrideType>(types[0] ?? 'ROUTING')
  const [systemNote, setSystemNote] = useState('')
  const [staffNote, setStaffNote] = useState('')
  const [reason, setReason] = useState('')

  const mutation = useMutation({
    mutationFn: () =>
      createOverride(visitId, {
        override_type: overrideType,
        // The backend validates structured decision keys for OVERRIDE decisions;
        // this general review form records an accept decision for the audit
        // trail. Structured overrides use the dedicated visit actions.
        decision_type: 'ACCEPT_RECOMMENDATION',
        system_recommendation: { note: systemNote.trim() },
        staff_decision: { note: staffNote.trim() },
        reason: reason.trim(),
        apply_decision: false,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['visit', visitId] })
      queryClient.invalidateQueries({ queryKey: ['visits'] })
      queryClient.invalidateQueries({ queryKey: ['queue'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] })
      onClose()
    },
  })

  if (types.length === 0) return null

  return (
    <Modal
      open={open}
      title="Record override"
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form="override-form" disabled={mutation.isPending}>
            {mutation.isPending ? 'Recording…' : 'Record override'}
          </Button>
        </>
      }
    >
      <form
        id="override-form"
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault()
          mutation.mutate()
        }}
      >
        <Field label="Override type" htmlFor="override-type">
          <Select
            id="override-type"
            value={overrideType}
            onChange={(event) => setOverrideType(event.target.value as OverrideType)}
          >
            {types.map((type) => (
              <option key={type} value={type}>
                {overrideTypeLabel(type)}
              </option>
            ))}
          </Select>
        </Field>

        <Field label="System recommendation" htmlFor="override-system">
          <Input
            id="override-system"
            required
            placeholder="What the system suggested"
            value={systemNote}
            onChange={(event) => setSystemNote(event.target.value)}
          />
        </Field>

        <Field label="Your decision" htmlFor="override-staff">
          <Input
            id="override-staff"
            required
            placeholder="The decision you are recording"
            value={staffNote}
            onChange={(event) => setStaffNote(event.target.value)}
          />
        </Field>

        <Field label="Reason (required)" htmlFor="override-reason">
          <Textarea
            id="override-reason"
            required
            placeholder="Why are you recording this decision?"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </Field>

        <p className="text-xs text-ink-faint">
          Overrides are recorded for the audit trail.
        </p>

        <FormError error={mutation.error} />
      </form>
    </Modal>
  )
}
