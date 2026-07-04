/** Small display formatters for clinic timestamps and durations. */

/** Local wall-clock time, e.g. "2:07 PM". */
export function formatClockTime(value: Date | string | number): string {
  const date = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
}

/** "Updated 2:07 PM" label for last-refreshed indicators. */
export function formatUpdatedAt(value: Date | string | number): string {
  const time = formatClockTime(value)
  return time === '—' ? 'Not yet loaded' : `Updated ${time}`
}

/** Local date and time, e.g. "Jul 4, 2:07 PM". */
export function formatDateTime(value: Date | string | number): string {
  const date = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

/** Whole-minute duration, e.g. "13 min". */
export function formatMinutes(minutes: number): string {
  if (!Number.isFinite(minutes)) return '—'
  return `${Math.round(minutes)} min`
}

/** Percentage with a single trailing symbol, e.g. "12%". */
export function formatPercent(value: number): string {
  if (!Number.isFinite(value)) return '—'
  return `${Math.round(value)}%`
}
