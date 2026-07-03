interface EmptyStateProps {
  title: string
  hint?: string
}

export function EmptyState({ title, hint }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-border-strong bg-parchment/60 px-6 py-10 text-center">
      <div className="h-2.5 w-2.5 rounded-full bg-brass" />
      <p className="font-serif text-base text-ink">{title}</p>
      {hint && <p className="max-w-sm text-sm text-ink-muted">{hint}</p>}
    </div>
  )
}
