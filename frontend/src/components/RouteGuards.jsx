import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Spinner } from './Feedback'

/** Only logged-in users may see these pages. */
export function ProtectedRoute({ children }) {
  const { user, loading, serverDown } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner label={serverDown ? 'Connecting to the HobbyBot server… (is it running?)' : 'Loading your account…'} />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return children
}

/** Login/register pages: logged-in users go straight to their dashboard. */
export function PublicOnlyRoute({ children }) {
  const { user, loading, serverDown } = useAuth()
  if (loading) return <Spinner label={serverDown ? 'Connecting to the HobbyBot server…' : 'Loading…'} />
  if (user) return <Navigate to={user.onboarding_complete ? '/dashboard' : '/setup'} replace />
  return children
}
