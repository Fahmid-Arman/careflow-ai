import { useState } from 'react'
import type { FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'

import { normalizeApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { Button } from '../components/ui/Button'
import { Field } from '../components/ui/Field'
import { Input } from '../components/ui/Input'

const DEMO_USERS = [
  'cf_admin',
  'cf_frontdesk',
  'cf_triage',
  'cf_provider_1',
  'cf_diagnostic',
]

export function LoginPage() {
  const { isAuthenticated, isLoading, login } = useAuth()
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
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

  return (
    <div className="flex min-h-screen items-center justify-center bg-parchment px-4">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <h1 className="font-serif text-3xl font-semibold tracking-tight text-ink">
            CareFlow <span className="text-terracotta">AI</span>
          </h1>
          <p className="mt-2 text-sm text-ink-muted">
            OPD queue and diagnostic flow operations
          </p>
        </div>

        <div className="rounded-card border border-border bg-surface p-6 shadow-card">
          <h2 className="font-serif text-lg font-medium text-ink">Staff sign in</h2>
          <form className="mt-5 space-y-4" onSubmit={(e) => void handleSubmit(e)}>
            <Field label="Username" htmlFor="username">
              <Input
                id="username"
                name="username"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
              />
            </Field>
            <Field label="Password" htmlFor="password">
              <Input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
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

        <div className="mt-4 rounded-card border border-border bg-brass-tint/60 px-5 py-4">
          <p className="text-xs font-semibold tracking-wide text-brass uppercase">
            Demo credentials
          </p>
          <p className="mt-2 text-xs leading-relaxed text-ink-muted">
            {DEMO_USERS.join(' · ')}
            <br />
            Password: <span className="font-medium text-ink">careflow-demo-123</span>
          </p>
        </div>

        <p className="mt-4 text-center text-xs text-ink-faint">
          Synthetic demo environment — no real patient data.
        </p>
      </div>
    </div>
  )
}
