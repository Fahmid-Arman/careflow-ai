import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { normalizeApiError } from '../../api/client'
import { getOverrides } from '../../api/visits'
import { availableOverrideTypes } from '../../auth/roleAccess'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { EmptyState } from '../../components/ui/EmptyState'
import { InlineError } from '../../components/ui/InlineError'
import { SkeletonBlock } from '../../components/ui/SkeletonBlock'
import { OverrideCard } from './OverrideCard'
import { OverrideCreateModal } from './OverrideCreateModal'
import type { UserRole } from '../../api/types'

interface OverrideHistoryPanelProps {
  visitId: number
  role: UserRole
}

export function OverrideHistoryPanel({ visitId, role }: OverrideHistoryPanelProps) {
  const [modalOpen, setModalOpen] = useState(false)
  const canCreate = availableOverrideTypes(role).length > 0

  const query = useQuery({
    queryKey: ['visit', visitId, 'overrides'],
    queryFn: () => getOverrides(visitId),
  })

  const overrides = [...(query.data?.results ?? [])].sort((a, b) =>
    b.created_at.localeCompare(a.created_at),
  )

  return (
    <Card
      title="Staff Overrides"
      subtitle="Recommendation vs. staff decision, logged for accountability."
      action={
        canCreate ? (
          <Button size="sm" onClick={() => setModalOpen(true)}>
            Record override
          </Button>
        ) : undefined
      }
    >
      {query.isLoading ? (
        <div className="space-y-2">
          <SkeletonBlock className="h-20" />
          <SkeletonBlock className="h-20" />
        </div>
      ) : query.isError ? (
        <InlineError
          message={normalizeApiError(query.error).message}
          onRetry={() => void query.refetch()}
        />
      ) : overrides.length === 0 ? (
        <EmptyState
          title="No staff overrides recorded for this visit"
          hint="Recorded accept/override decisions will appear here."
        />
      ) : (
        <div className="space-y-3">
          {overrides.map((override) => (
            <OverrideCard key={override.id} override={override} />
          ))}
        </div>
      )}

      <OverrideCreateModal
        visitId={visitId}
        role={role}
        open={modalOpen}
        onClose={() => setModalOpen(false)}
      />
    </Card>
  )
}
