import { useLocation, useNavigate } from "react-router-dom";

/** After signing in, go back to the page the user originally wanted (or the dashboard). */
export function useRedirectAfterLogin() {
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  return () => navigate(from && from !== "/login" ? from : "/dashboard", { replace: true });
}
