import { Badge } from '../../components/ui/Badge'
import { stepStatusLabel, stepStatusTone } from './flowMeta'

export function StepStatusBadge({ status }: { status: string }) {
  return <Badge tone={stepStatusTone(status)}>{stepStatusLabel(status)}</Badge>
}
