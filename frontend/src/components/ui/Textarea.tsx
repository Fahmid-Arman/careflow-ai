import type { TextareaHTMLAttributes } from 'react'

export function Textarea({
  className = '',
  rows = 3,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      rows={rows}
      className={`w-full rounded-lg border border-border-strong bg-elevated px-3 py-2 text-sm text-ink placeholder:text-ink-faint focus:border-terracotta focus:outline-none focus:ring-2 focus:ring-terracotta/25 ${className}`}
      {...props}
    />
  )
}
