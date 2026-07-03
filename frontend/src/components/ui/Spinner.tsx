interface SpinnerProps {
  label?: string
}

export function Spinner({ label }: SpinnerProps) {
  return (
    <div className="flex flex-col items-center gap-3" role="status">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-border-strong border-t-terracotta" />
      {label && <p className="text-sm text-ink-muted">{label}</p>}
      <span className="sr-only">Loading</span>
    </div>
  )
}
