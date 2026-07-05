import { Badge } from '../../components/ui/Badge'
import { overrideTypeLabel } from './overrideMeta'

export function OverrideTypeBadge({ type }: { type: string }) {
  return <Badge tone="brass">{overrideTypeLabel(type)}</Badge>
}
