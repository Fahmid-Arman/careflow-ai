export interface RouteMeta {
  title: string
  subtitle: string
}

const ROUTE_META: Record<string, RouteMeta> = {
  '/dashboard': {
    title: 'Dashboard',
    subtitle: "Today's clinic operations at a glance",
  },
  '/queue': {
    title: 'Live Queue',
    subtitle: 'Deterministic service order across departments',
  },
  '/intake': {
    title: 'Patient Intake',
    subtitle: 'Register a synthetic visit and route it to care',
  },
  '/visits': {
    title: 'Visits',
    subtitle: 'Every synthetic patient visit',
  },
  '/flow': {
    title: 'Flow Board',
    subtitle: 'OPD and diagnostic steps grouped by status',
  },
}

/** Small context label shown in the topbar for the active route. */
export function getRouteMeta(pathname: string): RouteMeta {
  if (ROUTE_META[pathname]) return ROUTE_META[pathname]
  if (pathname.startsWith('/visits/')) {
    return { title: 'Visit Detail', subtitle: 'Full workflow for one patient visit' }
  }
  return { title: 'CareFlow AI', subtitle: 'Clinic operations workspace' }
}
