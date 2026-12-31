import { Navigate, Outlet, useLocation } from "react-router";
import { useProfile } from "../api/account";
import { ErrorState, Loading } from "../components/ui";
import NotFoundPage from "../pages/NotFoundPage";
import { useAuth } from "./AuthContext";

/** Pages inside this route need a login. */
export function RequireLogin() {
  const { isLoggedIn, hasExpired } = useAuth();
  const { pathname } = useLocation();
  if (isLoggedIn) return <Outlet />;
  // After an expired session, come back to the same page. After logging out, start afresh.
  return <Navigate to="/login" replace state={hasExpired ? { from: pathname } : null} />;
}

/** For everybody else these pages do not exist. The server refuses their requests in any case. */
export function RequireAdmin() {
  const profile = useProfile();
  if (profile.data) return profile.data.is_admin ? <Outlet /> : <NotFoundPage />;
  if (profile.error) return <ErrorState error={profile.error} onRetry={() => void profile.refetch()} />;
  return <Loading />;
}

/** The start page, login and registration are only for people who are logged out. */
export function RequireLogout() {
  const { isLoggedIn } = useAuth();
  const state: unknown = useLocation().state;
  const from = typeof state === "object" && state !== null && "from" in state ? state.from : null;
  if (isLoggedIn) return <Navigate to={typeof from === "string" ? from : "/dashboard"} replace />;
  return <Outlet />;
}
