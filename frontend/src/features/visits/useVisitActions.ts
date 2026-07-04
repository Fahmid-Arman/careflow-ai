import { useMutation, useQueryClient } from '@tanstack/react-query'

import {
  classifyVisit,
  createWaitEstimate,
  generateFlowPlan,
  markVisitWaiting,
  recalculatePriority,
} from '../../api/visits'

/** Role-aware visit workflow mutations, each wired to the right cache
 * invalidations. Panels consume the individual mutations they own. */
export function useVisitActions(visitId: number) {
  const queryClient = useQueryClient()

  const invalidateVisit = () =>
    queryClient.invalidateQueries({ queryKey: ['visit', visitId] })
  const invalidateVisits = () =>
    queryClient.invalidateQueries({ queryKey: ['visits'] })
  const invalidateQueue = () =>
    queryClient.invalidateQueries({ queryKey: ['queue'] })
  const invalidateDashboard = () =>
    queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] })

  const classify = useMutation({
    mutationFn: () => classifyVisit(visitId),
    onSuccess: () => {
      invalidateVisit()
      invalidateVisits()
    },
  })

  const recalculate = useMutation({
    mutationFn: () => recalculatePriority(visitId),
    onSuccess: () => {
      invalidateVisit()
      invalidateQueue()
    },
  })

  const estimateWait = useMutation({
    mutationFn: () => createWaitEstimate(visitId),
    onSuccess: invalidateVisit,
  })

  const generateFlow = useMutation({
    mutationFn: () => generateFlowPlan(visitId),
    onSuccess: invalidateVisit,
  })

  const markWaiting = useMutation({
    mutationFn: () => markVisitWaiting(visitId),
    onSuccess: () => {
      invalidateVisit()
      invalidateVisits()
      invalidateQueue()
      invalidateDashboard()
    },
  })

  return { classify, recalculate, estimateWait, generateFlow, markWaiting }
}

export type VisitActions = ReturnType<typeof useVisitActions>
