import { NavLink } from 'react-router-dom'

import { useAuth } from '../../auth/useAuth'
import {
  canUseIntake, canViewDashboard, canViewFlowBoard,
} from '../../auth/roleAccess'

interface NavItem {
  to: string
  label: string
}

export function Sidebar() {
  const { user } = useAuth()
  if (!user) return null

  const items: NavItem[] = []
  if (canViewDashboard(user.role)) items.push({ to: '/dashboard', label: 'Dashboard' })
  items.push({ to: '/queue', label: 'Queue' })
  if (canUseIntake(user.role)) items.push({ to: '/intake', label: 'Intake' })
  items.push({ to: '/visits', label: 'Visits' })
  if (canViewFlowBoard(user.role)) items.push({ to: '/flow', label: 'Flow Board' })

  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-border bg-parchment">
      <div className="px-6 pt-7 pb-6">
        <p className="font-serif text-xl font-semibold tracking-tight text-ink">
          CareFlow <span className="text-terracotta">AI</span>
        </p>
        <p className="mt-1 text-[11px] font-medium tracking-wide text-ink-faint uppercase">
          Clinic Operations
        </p>
      </div>

      <nav className="flex-1 space-y-1 px-3">
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `block rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-terracotta-tint text-terracotta-hover'
                  : 'text-ink-muted hover:bg-sand hover:text-ink'
              }`
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-border px-6 py-4">
        <p className="text-sm font-medium text-ink">{user.username}</p>
        <p className="text-xs text-ink-faint">{user.role_display}</p>
      </div>
    </aside>
  )
}
