import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { EmptyState } from '../../components/ui/EmptyState'
import { FormError } from '../../components/ui/FormError'
import { formatPercent } from '../../lib/format'
import { canClassifyVisit } from '../../auth/roleAccess'
import type { UserRole, VisitDetail } from '../../api/types'
import type { VisitActions } from './useVisitActions'

interface ClassificationPanelProps {
  visit: VisitDetail
  actions: VisitActions
  role: UserRole
}

export function ClassificationPanel({ visit, actions, role }: ClassificationPanelProps) {
  const classification = visit.classification
  const canClassify = canClassifyVisit(role)
  const { classify } = actions

  return (
    <Card
      title="Classification"
      subtitle="Suggested service lane and rule explanation."
      action={
        canClassify ? (
          <Button
            size="sm"
            variant="secondary"
            onClick={() => classify.mutate()}
            disabled={classify.isPending}
          >
            {classify.isPending
              ? 'Classifying…'
              : classification
                ? 'Re-classify'
                : 'Classify visit'}
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-3">
        {classification ? (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="terracotta">
                {classification.predicted_lane.name}
              </Badge>
              <Badge tone="sage">
                {formatPercent(classification.confidence * 100)} confidence
              </Badge>
              <Badge tone="neutral">{classification.method}</Badge>
            </div>
            <p className="text-sm text-ink">{classification.explanation.reason}</p>
            {classification.explanation.matched_terms.length > 0 && (
              <p className="text-xs text-ink-muted">
                Matched terms: {classification.explanation.matched_terms.join(', ')}
              </p>
            )}
            {classification.explanation.note && (
              <p className="text-xs text-ink-faint">
                {classification.explanation.note}
              </p>
            )}
          </>
        ) : (
          <EmptyState
            title="Not classified yet"
            hint="Run classification to suggest a service lane and urgency."
          />
        )}

        {!canClassify && (
          <p className="text-xs text-ink-faint">
            Your role cannot run classification.
          </p>
        )}
        {classify.isSuccess && (
          <p className="text-xs font-medium text-sage-deep">Classification updated.</p>
        )}
        <FormError error={classify.error} />
      </div>
    </Card>
  )
}
