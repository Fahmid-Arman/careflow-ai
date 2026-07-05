import { useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { normalizeApiError } from '../api/client'
import { getDepartments } from '../api/catalog'
import { getDiagnosticSteps } from '../api/steps'
import type { StepListParams } from '../api/steps'
import { useAuth } from '../auth/useAuth'
import { AccessRestricted } from '../components/layout/AccessRestricted'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { InlineError } from '../components/ui/InlineError'
import { RefreshButton } from '../components/ui/RefreshButton'
import { SkeletonBlock } from '../components/ui/SkeletonBlock'
import { FlowBoardFilters } from '../features/flow/FlowBoardFilters'
import type { FlowFilterValues } from '../features/flow/FlowBoardFilters'
import { FlowStepCard } from '../features/flow/FlowStepCard'
import { FLOW_COLUMNS } from '../features/flow/flowMeta'
import { formatUpdatedAt } from '../lib/format'
import type { DiagnosticStep, UserRole } from '../api/types'

const EMPTY_FILTERS: FlowFilterValues = { status: '', department: '', step_type: '' }
const FLOW_REFRESH_MS = 15_000
const CATALOG_STALE_MS = 5 * 60_000

export function FlowBoardPage() {
  const { user } = useAuth()
  const [filters, setFilters] = useState<FlowFilterValues>(EMPTY_FILTERS)

  const departments = useQuery({
    queryKey: ['departments'],
    queryFn: getDepartments,
    staleTime: CATALOG_STALE_MS,
  })

  const steps = useQuery({
    queryKey: ['diagnostic-steps', filters],
    queryFn: () => getDiagnosticSteps(filters as StepListParams),
    refetchInterval: FLOW_REFRESH_MS,
    placeholderData: keepPreviousData,
  })

  const rows = steps.data?.results ?? []

  function updateFilter(name: keyof FlowFilterValues, value: string) {
    setFilters((prev) => ({ ...prev, [name]: value }))
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-ink">Flow Board</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Track OPD and diagnostic workflow steps across active visits.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {steps.data && (
            <span className="text-xs text-ink-faint">
              {formatUpdatedAt(steps.dataUpdatedAt)}
            </span>
          )}
          <RefreshButton
            onClick={() => void steps.refetch()}
            isFetching={steps.isFetching}
          />
        </div>
      </header>

      <Card title="Filter steps" subtitle="Narrow by status, department, or step type.">
        <FlowBoardFilters
          departments={departments.data ?? []}
          values={filters}
          onChange={updateFilter}
          onClear={() => setFilters(EMPTY_FILTERS)}
        />
      </Card>

      {steps.isLoading ? (
        <BoardSkeleton />
      ) : steps.isError ? (
        <FlowError error={steps.error} onRetry={() => void steps.refetch()} />
      ) : rows.length === 0 ? (
        <Card>
          <EmptyState
            title="No workflow steps match these filters"
            hint="Adjust the filters above or clear them to see all steps."
          />
        </Card>
      ) : (
        <FlowBoard steps={rows} role={user?.role ?? 'PROVIDER'} />
      )}
    </div>
  )
}

function FlowBoard({ steps, role }: { steps: DiagnosticStep[]; role: UserRole }) {
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {FLOW_COLUMNS.map((column) => {
        const columnSteps = steps.filter((step) =>
          (column.statuses as string[]).includes(step.status),
        )
        return (
          <section
            key={column.key}
            className="rounded-card border border-border bg-surface shadow-card"
          >
            <header className="flex items-center justify-between border-b border-border px-4 py-3">
              <h2 className="font-serif text-base font-medium text-ink">
                {column.label}
              </h2>
              <span className="text-xs text-ink-faint">{columnSteps.length}</span>
            </header>
            <div className="space-y-3 px-3 py-3">
              {columnSteps.length === 0 ? (
                <p className="px-1 py-4 text-center text-xs text-ink-faint">
                  No steps here.
                </p>
              ) : (
                columnSteps.map((step) => (
                  <FlowStepCard key={step.id} step={step} role={role} />
                ))
              )}
            </div>
          </section>
        )
      })}
    </div>
  )
}

function BoardSkeleton() {
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: 4 }).map((_, index) => (
        <SkeletonBlock key={index} className="h-64" />
      ))}
    </div>
  )
}

function FlowError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const apiError = normalizeApiError(error)
  if (apiError.status === 403) return <AccessRestricted />
  return (
    <Card>
      <InlineError message={apiError.message} onRetry={onRetry} />
    </Card>
  )
}
