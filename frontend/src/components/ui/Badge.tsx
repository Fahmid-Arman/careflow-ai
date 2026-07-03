import type { ReactNode } from 'react'

export type BadgeTone =
  | 'neutral'
  | 'sage'
  | 'terracotta'
  | 'amber'
  | 'clay'
  | 'brass'

const toneClasses: Record<BadgeTone, string> = {
  neutral: 'border-border-strong bg-sand text-ink-muted',
  sage: 'border-sage/40 bg-sage-tint text-sage-deep',
  terracotta: 'border-terracotta/40 bg-terracotta-tint text-terracotta-hover',
  amber: 'border-amber/40 bg-amber-tint text-amber',
  clay: 'border-clay/40 bg-clay-tint text-clay',
  brass: 'border-brass/40 bg-brass-tint text-brass',
}

interface BadgeProps {
  tone?: BadgeTone
  children: ReactNode
  className?: string
}

export function Badge({ tone = 'neutral', children, className = '' }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide uppercase ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  )
}
