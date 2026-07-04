import { useState } from 'react'
import type { FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'

import { normalizeApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { Button } from '../components/ui/Button'
import { Field } from '../components/ui/Field'
import { Input } from '../components/ui/Input'

const DEMO_PASSWORD = 'careflow-demo-123'

const DEMO_ACCOUNTS = [
  { role: 'Admin', username: 'cf_admin' },
  { role: 'Front Desk', username: 'cf_frontdesk' },
  { role: 'Triage Nurse', username: 'cf_triage' },
  { role: 'Provider', username: 'cf_provider_1' },
  { role: 'Diagnostic Staff', username: 'cf_diagnostic' },
]

export function LoginPage() {
  const { isAuthenticated, isLoading, login } = useAuth()
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (!isLoading && isAuthenticated) {
    return <Navigate to="/" replace />
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await login(username, password)
      navigate('/', { replace: true })
    } catch (err) {
      setError(normalizeApiError(err).message)
    } finally {
      setSubmitting(false)
    }
  }

  function fillDemoAccount(demoUsername: string) {
    setUsername(demoUsername)
    setPassword(DEMO_PASSWORD)
    setError(null)
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-parchment px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <h1 className="font-serif text-3xl font-semibold tracking-tight text-ink">
            CareFlow <span className="text-terracotta">AI</span>
          </h1>
          <p className="mt-2 text-sm text-ink-muted">
            AI-assisted OPD queue and diagnostic flow operations
          </p>
        </div>

        <div className="rounded-card border border-border bg-surface p-6 shadow-card">
          <h2 className="font-serif text-lg font-medium text-ink">Staff sign in</h2>
          <form
            className="mt-5 space-y-4"
            onSubmit={(e) => void handleSubmit(e)}
            noValidate
          >
            <Field label="Username" htmlFor="username">
              <Input
                id="username"
                name="username"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                disabled={submitting}
                required
              />
            </Field>

            <Field label="Password" htmlFor="password">
              <div className="relative">
                <Input
                  id="password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={submitting}
                  className="pr-14"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute inset-y-0 right-0 px-3 text-xs font-medium text-ink-muted transition-colors hover:text-ink"
                >
                  {showPassword ? 'Hide' : 'Show'}
                </button>
              </div>
            </Field>

            {error && (
              <p
                role="alert"
                className="rounded-lg border border-clay/40 bg-clay-tint px-3 py-2 text-sm text-clay"
              >
                {error}
              </p>
            )}

            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? 'Signing in…' : 'Sign in'}
            </Button>
          </form>
        </div>

        <div className="mt-4 rounded-card border border-border bg-brass-tint/50 px-5 py-4">
          <p className="text-xs font-semibold tracking-wide text-brass uppercase">
            Demo credentials
          </p>
          <div className="mt-2 space-y-0.5">
            {DEMO_ACCOUNTS.map((account) => (
              <button
                key={account.username}
                type="button"
                onClick={() => fillDemoAccount(account.username)}
                disabled={submitting}
                className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-xs transition-colors hover:bg-elevated disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span className="font-medium text-ink">{account.role}</span>
                <span className="font-mono text-ink-muted">{account.username}</span>
              </button>
            ))}
          </div>
          <p className="mt-2 border-t border-brass/20 pt-2 text-xs text-ink-muted">
            Password for every account:{' '}
            <span className="font-medium text-ink">{DEMO_PASSWORD}</span>
          </p>
        </div>

        <p className="mt-4 text-center text-xs text-ink-faint">
          Demo data is synthetic and for workflow simulation only.
        </p>
      </div>
    </div>
  )
}
