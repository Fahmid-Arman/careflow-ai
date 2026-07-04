import { Badge } from '../../components/ui/Badge'
import { visitStatusLabel, visitStatusTone } from './visitMeta'

export function VisitStatusBadge({ status }: { status: string }) {
  return <Badge tone={visitStatusTone(status)}>{visitStatusLabel(status)}</Badge>
}
