// Shows the pages inside only to the given role ('student' or 'admin'); others go home.
// The backend checks roles too: this only keeps people out of screens they cannot use.
import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from './AuthContext';

export default function RoleGuard({ role }) {
  const { user } = useAuth();
  if (user?.role !== role) return <Navigate to="/" replace />;
  return <Outlet />;
}
