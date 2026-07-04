import { Button } from './Button'

interface InlineErrorProps {
  message: string
  title?: string
  onRetry?: () => void
  /** `restricted` renders a calmer not-permitted state without a retry action. */
  variant?: 'error' | 'restricted'
}

/** Polished inline error / not-permitted card for a data section. */
export function InlineError({
  message,
  title,
  onRetry,
  variant = 'error',
}: InlineErrorProps) {
  const restricted = variant === 'restricted'
  const heading = title ?? (restricted ? 'Access restricted' : 'Could not load this section')

  return (
    <div
      role="alert"
      className="flex flex-col items-center gap-3 rounded-lg border border-border-strong bg-parchment/60 px-6 py-10 text-center"
    >
      <div
        className={`flex h-10 w-10 items-center justify-center rounded-full ${
          restricted
            ? 'bg-terracotta-tint text-terracotta'
            : 'bg-clay-tint text-clay'
        }`}
      >
        <svg
          viewBox="0 0 24 24"
          className="h-5 w-5"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          {restricted ? (
            <>
              <rect x="5" y="11" width="14" height="9" rx="2" />
              <path d="M8 11V8a4 4 0 0 1 8 0v3" />
            </>
          ) : (
            <>
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8v5" />
              <path d="M12 16h.01" />
            </>
          )}
        </svg>
      </div>
      <p className="font-serif text-base text-ink">{heading}</p>
      <p className="max-w-sm text-sm text-ink-muted">{message}</p>
      {onRetry && !restricted && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}
