import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { normalizeApiError } from '../api/client'
import { getDepartments, getServiceLanes } from '../api/catalog'
import { getVisits } from '../api/visits'
import type { VisitListParams } from '../api/visits'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { InlineError } from '../components/ui/InlineError'
import { RefreshButton } from '../components/ui/RefreshButton'
import { SkeletonBlock } from '../components/ui/SkeletonBlock'
import { VisitFilters } from '../features/visits/VisitFilters'
import type { VisitFilterValues } from '../features/visits/VisitFilters'
import { VisitsTable } from '../features/visits/VisitsTable'
import { formatUpdatedAt } from '../lib/format'

const EMPTY_FILTERS: VisitFilterValues = {
  status: '',
  department: '',
  service_lane: '',
}

const CATALOG_STALE_MS = 5 * 60_000

export function VisitsPage() {
  const navigate = useNavigate()
  const [filters, setFilters] = useState<VisitFilterValues>(EMPTY_FILTERS)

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

  const visits = useQuery({
    queryKey: ['visits', filters],
    queryFn: () => getVisits(filters as VisitListParams),
    placeholderData: keepPreviousData,
  })

  const rows = visits.data?.results ?? []

  function updateFilter(name: keyof VisitFilterValues, value: string) {
    setFilters((prev) => ({ ...prev, [name]: value }))
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-ink">Visits</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Browse registered OPD visits and open workflow details.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {visits.data && (
            <span className="text-xs text-ink-faint">
              {formatUpdatedAt(visits.dataUpdatedAt)}
            </span>
          )}
          <RefreshButton
            onClick={() => void visits.refetch()}
            isFetching={visits.isFetching}
          />
        </div>
      </header>

      <Card title="Filter visits" subtitle="Narrow by status, department, or lane.">
        <VisitFilters
          departments={departments.data ?? []}
          serviceLanes={serviceLanes.data ?? []}
          values={filters}
          onChange={updateFilter}
          onClear={() => setFilters(EMPTY_FILTERS)}
        />
      </Card>

      <Card
        title="Registered visits"
        action={
          visits.data ? (
            <span className="text-xs text-ink-faint">{visits.data.count} total</span>
          ) : undefined
        }
      >
        {visits.isLoading ? (
          <div className="space-y-2">
            {Array.from({ length: 6 }).map((_, index) => (
              <SkeletonBlock key={index} className="h-10" />
            ))}
          </div>
        ) : visits.isError ? (
          <InlineError
            message={normalizeApiError(visits.error).message}
            onRetry={() => void visits.refetch()}
          />
        ) : rows.length === 0 ? (
          <EmptyState
            title="No visits match these filters"
            hint="Adjust the filters above or clear them to see all visits."
          />
        ) : (
          <VisitsTable
            visits={rows}
            onRowClick={(visitId) => navigate(`/visits/${visitId}`)}
          />
        )}
      </Card>
    </div>
  )
}
