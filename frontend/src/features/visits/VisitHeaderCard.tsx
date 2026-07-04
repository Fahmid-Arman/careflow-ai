import { Badge } from '../../components/ui/Badge'
import { Card } from '../../components/ui/Card'
import { formatDateTime } from '../../lib/format'
import { VisitStatusBadge } from './VisitStatusBadge'
import { urgencyLabel, urgencyTone, visitTypeLabel } from './visitMeta'
import type { VisitDetail } from '../../api/types'

function Meta({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
        {label}
      </p>
      <div className="mt-1 text-sm text-ink">{children}</div>
    </div>
  )
}

export function VisitHeaderCard({ visit }: { visit: VisitDetail }) {
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="font-serif text-2xl font-semibold text-ink">
              {visit.visit_code}
            </h1>
            <VisitStatusBadge status={visit.status} />
            {visit.risk_flag && <Badge tone="terracotta">Risk flag</Badge>}
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            {visit.patient.full_name} · {visit.patient.patient_code}
          </p>
        </div>
        <Badge tone={urgencyTone(visit.urgency_hint)}>
          {urgencyLabel(visit.urgency_hint)} urgency
        </Badge>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Meta label="Visit type">{visitTypeLabel(visit.visit_type)}</Meta>
        <Meta label="Arrival">{formatDateTime(visit.arrival_time)}</Meta>
        <Meta label="Priority score">
          <span className="stat-number font-serif text-base">
            {visit.priority_score}
          </span>
        </Meta>
        <Meta label="Assigned provider">
          {visit.assigned_provider ? visit.assigned_provider.display_name : '—'}
        </Meta>
      </div>

      {visit.chief_complaint_text && (
        <div className="mt-5 rounded-lg border border-border bg-parchment/60 px-4 py-3">
          <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
            Chief complaint
          </p>
          <p className="mt-1 text-sm text-ink">{visit.chief_complaint_text}</p>
        </div>
      )}
    </Card>
  )
}
