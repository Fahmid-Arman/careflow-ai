import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { normalizeApiError } from '../api/client'
import { getDepartments, getServiceLanes } from '../api/catalog'
import { getQueue } from '../api/queue'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { InlineError } from '../components/ui/InlineError'
import { RefreshButton } from '../components/ui/RefreshButton'
import { SkeletonBlock } from '../components/ui/SkeletonBlock'
import { QueueFilters } from '../features/queue/QueueFilters'
import type { QueueFilterValues } from '../features/queue/QueueFilters'
import { QueueTable } from '../features/queue/QueueTable'
import { QUEUE_REFRESH_MS } from '../features/queue/queueMeta'
import { formatUpdatedAt } from '../lib/format'

const EMPTY_FILTERS: QueueFilterValues = {
  department: '',
  service_lane: '',
  state: '',
}

const CATALOG_STALE_MS = 5 * 60_000

export function QueuePage() {
  const navigate = useNavigate()
  const [filters, setFilters] = useState<QueueFilterValues>(EMPTY_FILTERS)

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

  const queue = useQuery({
    queryKey: ['queue', filters],
    queryFn: () => getQueue(filters),
    refetchInterval: QUEUE_REFRESH_MS,
    placeholderData: keepPreviousData,
  })

  const items = queue.data?.results ?? []

  function updateFilter(name: keyof QueueFilterValues, value: string) {
    setFilters((prev) => ({ ...prev, [name]: value }))
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-ink">
            Live queue
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Deterministic service order: emergency tier first, then priority score.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {queue.data && (
            <span className="text-xs text-ink-faint">
              {formatUpdatedAt(queue.dataUpdatedAt)}
            </span>
          )}
          <RefreshButton
            onClick={() => void queue.refetch()}
            isFetching={queue.isFetching}
          />
        </div>
      </header>

      <Card title="Filter queue" subtitle="Narrow the queue by department, lane, or state.">
        <QueueFilters
          departments={departments.data ?? []}
          serviceLanes={serviceLanes.data ?? []}
          values={filters}
          onChange={updateFilter}
          onClear={() => setFilters(EMPTY_FILTERS)}
        />
      </Card>

      <Card
        title="Ordered queue"
        subtitle="Rows are ranked by tier, then priority score."
        action={
          queue.data ? (
            <span className="text-xs text-ink-faint">
              {queue.data.count} in queue
            </span>
          ) : undefined
        }
      >
        {queue.isLoading ? (
          <QueueSkeleton />
        ) : queue.isError ? (
          <QueueError error={queue.error} onRetry={() => void queue.refetch()} />
        ) : items.length === 0 ? (
          <EmptyState
            title="No active queue entries match these filters"
            hint="Adjust the filters above or clear them to see the full queue."
          />
        ) : (
          <QueueTable
            items={items}
            onRowClick={(visitId) => navigate(`/visits/${visitId}`)}
          />
        )}
      </Card>
    </div>
  )
}

function QueueSkeleton() {
  return (
    <div className="space-y-2">
      {Array.from({ length: 6 }).map((_, index) => (
        <SkeletonBlock key={index} className="h-10" />
      ))}
    </div>
  )
}

function QueueError({
  error,
  onRetry,
}: {
  error: unknown
  onRetry: () => void
}) {
  const apiError = normalizeApiError(error)
  const restricted = apiError.status === 403

  return (
    <InlineError
      variant={restricted ? 'restricted' : 'error'}
      message={
        restricted
          ? 'Your role does not have access to the live queue.'
          : apiError.message
      }
      onRetry={restricted ? undefined : onRetry}
    />
  )
}
