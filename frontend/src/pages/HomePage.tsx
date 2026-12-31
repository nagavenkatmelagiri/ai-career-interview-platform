import { Navigate } from "react-router";
import { useProfile } from "../api/account";
import { Loading } from "../components/ui";
import DashboardPage from "./DashboardPage";

/** Where everybody arrives after logging in: administrators at their jobs, all others at the dashboard. */
export default function HomePage() {
  const profile = useProfile();
  if (profile.isPending) return <Loading />;
  return profile.data?.is_admin ? <Navigate to="/admin/jobs" replace /> : <DashboardPage />;
}
