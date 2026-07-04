import { Button } from './Button'

interface RefreshButtonProps {
  onClick: () => void
  isFetching?: boolean
}

/** Secondary button that spins its icon while a refetch is in flight. */
export function RefreshButton({ onClick, isFetching = false }: RefreshButtonProps) {
  return (
    <Button
      variant="secondary"
      size="sm"
      onClick={onClick}
      aria-label="Refresh"
    >
      <svg
        viewBox="0 0 24 24"
        className={`h-4 w-4 ${isFetching ? 'animate-spin' : ''}`}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="M21 12a9 9 0 1 1-3-6.7" />
        <path d="M21 4v4h-4" />
      </svg>
      {isFetching ? 'Refreshing' : 'Refresh'}
    </Button>
  )
}
