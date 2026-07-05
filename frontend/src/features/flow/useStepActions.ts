import { useMutation, useQueryClient } from '@tanstack/react-query'

import { advanceDiagnosticStep } from '../../api/steps'
import type { StepStatus } from '../../api/types'

/** Advance mutation for one step, wired to the right cache invalidations.
 * `variables` holds the target status so a card can spin the right button. */
export function useStepActions(stepId: number, visitId: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (status: StepStatus) => advanceDiagnosticStep(stepId, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['diagnostic-steps'] })
      queryClient.invalidateQueries({ queryKey: ['visit', visitId] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] })
    },
  })
}
