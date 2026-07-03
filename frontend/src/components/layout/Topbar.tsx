import { useNavigate } from 'react-router-dom'

import { useAuth } from '../../auth/useAuth'
import { Button } from '../ui/Button'

export function Topbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <header className="flex h-16 items-center justify-between border-b border-border bg-surface px-6">
      <p className="text-sm text-ink-muted">
        Synthetic demo data only — no real patient records.
      </p>
      <div className="flex items-center gap-3">
        {user && (
          <span className="rounded-full border border-border-strong bg-sand px-3 py-1 text-xs font-medium text-ink-muted">
            {user.role_display}
          </span>
        )}
        <Button variant="secondary" size="sm" onClick={() => void handleLogout()}>
          Sign out
        </Button>
      </div>
    </header>
  )
}
