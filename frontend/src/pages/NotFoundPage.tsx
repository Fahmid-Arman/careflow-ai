import { Link } from 'react-router-dom'

export function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-parchment px-4 text-center">
      <p className="font-serif text-6xl font-semibold text-terracotta">404</p>
      <h1 className="mt-4 font-serif text-2xl font-medium text-ink">
        This page is not on the clinic map
      </h1>
      <p className="mt-2 max-w-sm text-sm text-ink-muted">
        The page you are looking for does not exist or has moved.
      </p>
      <Link
        to="/"
        className="mt-6 rounded-lg bg-terracotta px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-terracotta-hover"
      >
        Back to the clinic
      </Link>
    </div>
  )
}
