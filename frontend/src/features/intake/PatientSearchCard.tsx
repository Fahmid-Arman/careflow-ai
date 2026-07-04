import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { normalizeApiError } from '../../api/client'
import { getPatients } from '../../api/patients'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { InlineError } from '../../components/ui/InlineError'
import { Input } from '../../components/ui/Input'
import type { PatientListItem } from '../../api/types'

interface PatientSearchCardProps {
  onSelect: (patient: PatientListItem) => void
}

export function PatientSearchCard({ onSelect }: PatientSearchCardProps) {
  const [term, setTerm] = useState('')
  const [submitted, setSubmitted] = useState('')

  const search = useQuery({
    queryKey: ['patients', { q: submitted }],
    queryFn: () => getPatients({ q: submitted }),
    enabled: submitted.trim().length > 0,
  })

  const results = search.data?.results ?? []

  return (
    <div className="space-y-3">
      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          setSubmitted(term.trim())
        }}
      >
        <Input
          aria-label="Search patients"
          placeholder="Search by name or patient code"
          value={term}
          onChange={(event) => setTerm(event.target.value)}
        />
        <Button type="submit" variant="secondary">
          Search
        </Button>
      </form>

      {search.isError && (
        <InlineError
          message={normalizeApiError(search.error).message}
          onRetry={() => void search.refetch()}
        />
      )}

      {submitted && !search.isLoading && !search.isError && results.length === 0 && (
        <p className="text-sm text-ink-muted">
          No patients match “{submitted}”. Register a new one below.
        </p>
      )}

      {results.length > 0 && (
        <ul className="divide-y divide-border rounded-lg border border-border">
          {results.map((patient) => (
            <li key={patient.id}>
              <button
                type="button"
                onClick={() => onSelect(patient)}
                className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-parchment"
              >
                <span>
                  <span className="text-sm font-medium text-ink">
                    {patient.full_name}
                  </span>
                  <span className="block text-xs text-ink-faint">
                    {patient.patient_code} · age {patient.age}
                  </span>
                </span>
                {patient.risk_flag && <Badge tone="terracotta">Risk</Badge>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
