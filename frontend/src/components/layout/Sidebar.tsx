import { NavLink } from 'react-router-dom'

import { useAuth } from '../../auth/useAuth'
import { getRoleLabel } from '../../auth/rolePresentation'
import { getNavItems } from './navItems'

export function Sidebar() {
  const { user } = useAuth()
  if (!user) return null

  const items = getNavItems(user.role)

  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-border bg-parchment lg:flex">
      <div className="px-6 pt-7 pb-6">
        <p className="font-serif text-xl font-semibold tracking-tight text-ink">
          CareFlow <span className="text-terracotta">AI</span>
        </p>
        <p className="mt-1 text-[11px] font-medium tracking-wide text-ink-faint uppercase">
          Clinic Operations
        </p>
      </div>

      <div className="mx-6 border-t border-border" />

      <nav className="flex-1 space-y-1 px-3 pt-4">
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `block rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-terracotta-tint/70 text-terracotta-hover'
                  : 'text-ink-muted hover:bg-sand hover:text-ink'
              }`
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-border px-4 py-4">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-terracotta-tint font-serif text-sm font-semibold text-terracotta-hover">
            {getRoleLabel(user.role).charAt(0)}
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-ink">
              {getRoleLabel(user.role)}
            </p>
            <p className="text-xs text-ink-faint">Active session</p>
          </div>
        </div>
      </div>
    </aside>
  )
}
