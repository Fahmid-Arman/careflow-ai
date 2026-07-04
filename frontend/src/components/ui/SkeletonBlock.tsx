/** A soft pulsing placeholder used while live data loads. */
export function SkeletonBlock({ className = '' }: { className?: string }) {
  return (
    <div
      className={`animate-pulse rounded-md bg-sand ${className}`}
      aria-hidden="true"
    />
  )
}
