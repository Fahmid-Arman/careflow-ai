interface StatCardProps {
  label: string
  value: string | number
  hint?: string
  accent?: 'default' | 'terracotta' | 'sage' | 'amber'
}

const accentClasses = {
  default: 'text-ink',
  terracotta: 'text-terracotta',
  sage: 'text-sage-deep',
  amber: 'text-amber',
}

export function StatCard({ label, value, hint, accent = 'default' }: StatCardProps) {
  return (
    <div className="rounded-card border border-border bg-surface px-5 py-4 shadow-card">
      <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
        {label}
      </p>
      <p
        className={`stat-number mt-2 font-serif text-3xl font-medium ${accentClasses[accent]}`}
      >
        {value}
      </p>
      {hint && <p className="mt-1 text-xs text-ink-faint">{hint}</p>}
    </div>
  )
}
