import { Navigate, Route, Routes } from 'react-router-dom'

import { ProtectedRoute } from './auth/ProtectedRoute'
import { canViewDashboard } from './auth/roleAccess'
import { useAuth } from './auth/useAuth'
import { AppShell } from './components/layout/AppShell'
import { DashboardPage } from './pages/DashboardPage'
import { FlowBoardPage } from './pages/FlowBoardPage'
import { IntakePage } from './pages/IntakePage'
import { LoginPage } from './pages/LoginPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { QueuePage } from './pages/QueuePage'
import { VisitDetailPage } from './pages/VisitDetailPage'
import { VisitsPage } from './pages/VisitsPage'

/** Send each role to its natural landing page. */
function RoleHome() {
  const { user } = useAuth()
  if (user && canViewDashboard(user.role)) {
    return <Navigate to="/dashboard" replace />
  }
  return <Navigate to="/queue" replace />
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<RoleHome />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/queue" element={<QueuePage />} />
        <Route path="/intake" element={<IntakePage />} />
        <Route path="/visits" element={<VisitsPage />} />
        <Route path="/visits/:id" element={<VisitDetailPage />} />
        <Route path="/flow" element={<FlowBoardPage />} />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}
