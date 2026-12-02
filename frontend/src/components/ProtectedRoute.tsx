import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

/** Only lets signed-in users through; everyone else goes to /login. */
export function ProtectedRoute() {
  const { me, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="loading">Loading…</div>;
  if (!me) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Outlet />;
}

/** For /login and /signup: if you're already signed in, go to the overview instead. */
export function GuestOnly() {
  const { me, loading } = useAuth();
  if (loading) return <div className="loading">Loading…</div>;
  if (me) return <Navigate to="/" replace />;
  return <Outlet />;
}
