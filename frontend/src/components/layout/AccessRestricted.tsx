import { Link } from 'react-router-dom'

import { useAuth } from '../../auth/useAuth'
import { canViewDashboard } from '../../auth/roleAccess'
import { getRoleLabel } from '../../auth/rolePresentation'

/** Shown inside the app shell when a role opens a route it cannot use. */
export function AccessRestricted() {
  const { user } = useAuth()
  const homePath = user && canViewDashboard(user.role) ? '/dashboard' : '/queue'

  return (
    <div className="flex flex-col items-center gap-4 rounded-card border border-border bg-surface px-8 py-16 text-center shadow-card">
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-clay-tint text-clay">
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.75"
          aria-hidden="true"
        >
          <rect x="5" y="11" width="14" height="9" rx="2" />
          <path d="M8 11V7a4 4 0 0 1 8 0v4" />
        </svg>
      </div>
      <div>
        <h1 className="font-serif text-xl font-medium text-ink">Access restricted</h1>
        <p className="mt-2 max-w-sm text-sm text-ink-muted">
          {user ? getRoleLabel(user.role) : 'Your role'} does not have permission to
          view this page. Contact a clinic administrator if you believe this is a
          mistake.
        </p>
      </div>
      <Link
        to={homePath}
        className="rounded-lg bg-terracotta px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-terracotta-hover"
      >
        Return to your workspace
      </Link>
    </div>
  )
}
