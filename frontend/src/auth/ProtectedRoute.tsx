import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { canAccess, homePath } from '../navigation/nav';
import { useAuth } from './useAuth';

/** Sends signed-out users to /login and keeps users on the pages of their own role. */
export function ProtectedRoute() {
  const { user } = useAuth();
  const location = useLocation();

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  if (location.pathname === '/' || !canAccess(user.role, location.pathname)) {
    return <Navigate to={homePath(user.role)} replace />;
  }
  return <Outlet />;
}
