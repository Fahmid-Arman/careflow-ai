import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { createPatient } from '../../api/patients'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { FormError } from '../../components/ui/FormError'
import { Input } from '../../components/ui/Input'
import { Select } from '../../components/ui/Select'
import { Textarea } from '../../components/ui/Textarea'
import type { PatientListItem, PatientSex } from '../../api/types'

const SEX_OPTIONS: Array<{ value: PatientSex; label: string }> = [
  { value: 'UNSPECIFIED', label: 'Unspecified' },
  { value: 'MALE', label: 'Male' },
  { value: 'FEMALE', label: 'Female' },
  { value: 'OTHER', label: 'Other' },
]

interface PatientCreateFormProps {
  onCreated: (patient: PatientListItem) => void
}

export function PatientCreateForm({ onCreated }: PatientCreateFormProps) {
  const queryClient = useQueryClient()
  const [fullName, setFullName] = useState('')
  const [age, setAge] = useState('')
  const [sex, setSex] = useState<PatientSex>('UNSPECIFIED')
  const [phone, setPhone] = useState('')
  const [riskFlag, setRiskFlag] = useState(false)
  const [notes, setNotes] = useState('')

  const mutation = useMutation({
    mutationFn: () =>
      createPatient({
        full_name: fullName.trim(),
        age: Number(age),
        sex,
        phone: phone.trim(),
        risk_flag: riskFlag,
        notes: notes.trim(),
      }),
    onSuccess: (patient) => {
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      onCreated(patient)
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
        <Field label="Full name" htmlFor="patient-full-name">
          <Input
            id="patient-full-name"
            required
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
          />
        </Field>
        <Field label="Age" htmlFor="patient-age">
          <Input
            id="patient-age"
            type="number"
            min={1}
            required
            value={age}
            onChange={(event) => setAge(event.target.value)}
          />
        </Field>
        <Field label="Sex" htmlFor="patient-sex">
          <Select
            id="patient-sex"
            value={sex}
            onChange={(event) => setSex(event.target.value as PatientSex)}
          >
            {SEX_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Phone" htmlFor="patient-phone">
          <Input
            id="patient-phone"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
          />
        </Field>
      </div>

      <Field label="Notes" htmlFor="patient-notes">
        <Textarea
          id="patient-notes"
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
        />
      </Field>

      <label className="flex items-center gap-2 text-sm text-ink">
        <input
          type="checkbox"
          checked={riskFlag}
          onChange={(event) => setRiskFlag(event.target.checked)}
          className="h-4 w-4 rounded border-border-strong text-terracotta focus:ring-terracotta/25"
        />
        Flag as elevated clinical risk
      </label>

      <FormError error={mutation.error} />

      <Button type="submit" disabled={mutation.isPending}>
        {mutation.isPending ? 'Registering…' : 'Register patient'}
      </Button>
    </form>
  )
}
