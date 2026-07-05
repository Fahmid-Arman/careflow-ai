import type { UserRole } from '../api/types'

/** Short, product-facing role labels. The backend keeps the raw role enum and
 * its own `role_display`; the app chrome uses these clean labels instead so
 * technical usernames and long titles never surface in normal UI. */
const ROLE_LABELS: Record<UserRole, string> = {
  ADMIN: 'Admin',
  FRONT_DESK: 'Front Desk',
  TRIAGE_NURSE: 'Triage Nurse',
  PROVIDER: 'Doctor',
  DIAGNOSTIC_STAFF: 'Diagnostics',
}

export function getRoleLabel(role: UserRole): string {
  return ROLE_LABELS[role] ?? role
}

export function getRoleBadgeLabel(role: UserRole): string {
  return getRoleLabel(role)
}
