import { Navigate, Route, Routes } from 'react-router-dom'

import { ProtectedRoute } from './auth/ProtectedRoute'
import { RoleRoute } from './auth/RoleRoute'
import { canUseIntake, canViewDashboard, canViewFlowBoard } from './auth/roleAccess'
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
        <Route
          path="/dashboard"
          element={
            <RoleRoute allow={canViewDashboard}>
              <DashboardPage />
            </RoleRoute>
          }
        />
        {/* Queue and Visits are open to every clinic role; no guard needed. */}
        <Route path="/queue" element={<QueuePage />} />
        <Route
          path="/intake"
          element={
            <RoleRoute allow={canUseIntake}>
              <IntakePage />
            </RoleRoute>
          }
        />
        <Route path="/visits" element={<VisitsPage />} />
        <Route path="/visits/:id" element={<VisitDetailPage />} />
        <Route
          path="/flow"
          element={
            <RoleRoute allow={canViewFlowBoard}>
              <FlowBoardPage />
            </RoleRoute>
          }
        />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}
