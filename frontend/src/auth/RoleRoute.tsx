import type { ReactNode } from 'react'

import type { UserRole } from '../api/types'
import { AccessRestricted } from '../components/layout/AccessRestricted'
import { useAuth } from './useAuth'

interface RoleRouteProps {
  allow: (role: UserRole) => boolean
  children: ReactNode
}

/** Gate a route by role, rendering AccessRestricted instead of crashing or
 * silently redirecting when the signed-in role is not allowed here. Only
 * used for routes that are not visible to every clinic role (Queue and
 * Visits stay open to all five roles and need no guard). */
export function RoleRoute({ allow, children }: RoleRouteProps) {
  const { user } = useAuth()
  if (!user || !allow(user.role)) {
    return <AccessRestricted />
  }
  return <>{children}</>
}
