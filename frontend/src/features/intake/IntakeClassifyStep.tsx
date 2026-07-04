import { useMutation, useQueryClient } from '@tanstack/react-query'

import { classifyVisit } from '../../api/visits'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { FormError } from '../../components/ui/FormError'
import { formatPercent } from '../../lib/format'
import { canClassifyVisit } from '../../auth/roleAccess'
import type { ClassificationResult, UserRole } from '../../api/types'

interface IntakeClassifyStepProps {
  visitId: number
  role: UserRole
  classification: ClassificationResult | null
  onClassified: (result: ClassificationResult) => void
}

export function IntakeClassifyStep({
  visitId,
  role,
  classification,
  onClassified,
}: IntakeClassifyStepProps) {
  const queryClient = useQueryClient()
  const canClassify = canClassifyVisit(role)

  const mutation = useMutation({
    mutationFn: () => classifyVisit(visitId),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ['visit', visitId] })
      queryClient.invalidateQueries({ queryKey: ['visits'] })
      onClassified(result)
    },
  })

  if (!canClassify) {
    return (
      <p className="text-sm text-ink-faint">
        Your role cannot run classification. A triage nurse or admin can classify
        this visit.
      </p>
    )
  }

  return (
    <div className="space-y-3">
      {classification && (
        <div className="space-y-2 rounded-lg border border-border bg-parchment/60 px-4 py-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="terracotta">{classification.predicted_lane.name}</Badge>
            <Badge tone="sage">
              {formatPercent(classification.confidence * 100)} confidence
            </Badge>
            <Badge tone="neutral">{classification.predicted_urgency}</Badge>
          </div>
          <p className="text-sm text-ink">{classification.explanation.reason}</p>
        </div>
      )}

      <FormError error={mutation.error} />

      <Button
        variant="secondary"
        onClick={() => mutation.mutate()}
        disabled={mutation.isPending}
      >
        {mutation.isPending
          ? 'Classifying…'
          : classification
            ? 'Re-classify visit'
            : 'Classify visit'}
      </Button>
    </div>
  )
}
