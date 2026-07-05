import { useEffect, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../../auth/useAuth'
import { getRoleLabel } from '../../auth/rolePresentation'
import { Button } from '../ui/Button'
import { getNavItems } from './navItems'
import { getRouteMeta } from './routeMeta'

/** A slow clock: clinic staff need the time of day, not second precision. */
function useClock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 30_000)
    return () => window.clearInterval(id)
  }, [])
  return now
}

export function Topbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const now = useClock()

  const meta = getRouteMeta(location.pathname)
  const navItems = user ? getNavItems(user.role) : []

  async function handleLogout() {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="border-b border-border bg-surface">
      <header className="flex h-16 items-center justify-between gap-4 px-6">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold tracking-wide text-ink-faint uppercase">
            {meta.title}
          </p>
          <p className="truncate text-sm text-ink-muted">{meta.subtitle}</p>
        </div>

        <div className="flex shrink-0 items-center gap-3">
          <span className="hidden text-xs text-ink-faint sm:inline">
            {now.toLocaleDateString(undefined, {
              weekday: 'short',
              month: 'short',
              day: 'numeric',
            })}
            {' · '}
            {now.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })}
          </span>
          <span className="hidden rounded-full border border-border bg-sand px-2 py-0.5 text-[10px] font-medium tracking-wide text-ink-faint sm:inline">
            Synthetic
          </span>
          {user && (
            <span className="rounded-full border border-border-strong bg-elevated px-2.5 py-0.5 text-xs font-medium text-ink-muted">
              {getRoleLabel(user.role)}
            </span>
          )}
          <Button variant="secondary" size="sm" onClick={() => void handleLogout()}>
            Sign out
          </Button>
        </div>
      </header>

      {/* Compact nav for narrow viewports; the fixed sidebar takes over at lg. */}
      <nav className="flex gap-1 overflow-x-auto border-t border-border px-4 py-2 lg:hidden">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `shrink-0 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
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
    </div>
  )
}
