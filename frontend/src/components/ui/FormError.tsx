import { normalizeApiError } from '../../api/client'

/** Compact inline error box for mutations/forms, including DRF field errors. */
export function FormError({ error }: { error: unknown }) {
  if (!error) return null
  const apiError = normalizeApiError(error)
  const fields = apiError.fieldErrors ? Object.entries(apiError.fieldErrors) : []

  return (
    <div
      role="alert"
      className="rounded-lg border border-clay/40 bg-clay-tint px-3 py-2 text-sm text-clay"
    >
      <p className="font-medium">{apiError.message}</p>
      {fields.length > 0 && (
        <ul className="mt-1 space-y-0.5 text-xs">
          {fields.map(([field, messages]) => (
            <li key={field}>
              <span className="font-semibold">{field}:</span> {messages.join(' ')}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
