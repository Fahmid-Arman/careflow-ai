import { Badge } from '../../components/ui/Badge'
import { stepTypeLabel } from './flowMeta'

export function StepTypeBadge({ type }: { type: string }) {
  return <Badge tone="brass">{stepTypeLabel(type)}</Badge>
}
