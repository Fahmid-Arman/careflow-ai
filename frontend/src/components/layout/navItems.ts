import type { UserRole } from '../../api/types'
import { canUseIntake, canViewDashboard, canViewFlowBoard } from '../../auth/roleAccess'

export interface NavItem {
  to: string
  label: string
}

/** Nav items visible to a role, shared by the desktop sidebar and the
 * compact mobile nav strip so the two never drift out of sync. */
export function getNavItems(role: UserRole): NavItem[] {
  const items: NavItem[] = []
  if (canViewDashboard(role)) items.push({ to: '/dashboard', label: 'Dashboard' })
  items.push({ to: '/queue', label: 'Queue' })
  if (canUseIntake(role)) items.push({ to: '/intake', label: 'Intake' })
  items.push({ to: '/visits', label: 'Visits' })
  if (canViewFlowBoard(role)) items.push({ to: '/flow', label: 'Flow Board' })
  return items
}
