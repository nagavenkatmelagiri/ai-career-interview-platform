import { lazy } from "react";
import { Route, Routes } from "react-router";
import { RequireLogin, RequireLogout } from "./auth/guards";
import { Layout } from "./components/Layout";
import DashboardPage from "./pages/DashboardPage";
import InterviewPage from "./pages/InterviewPage";
import InterviewReportPage from "./pages/InterviewReportPage";
import InterviewsPage from "./pages/InterviewsPage";
import InterviewStartPage from "./pages/InterviewStartPage";
import JobPage from "./pages/JobPage";
import JobsPage from "./pages/JobsPage";
import LoginPage from "./pages/LoginPage";
import NotFoundPage from "./pages/NotFoundPage";
import ProfilePage from "./pages/ProfilePage";
import RegisterPage from "./pages/RegisterPage";
import ResumePage from "./pages/ResumePage";
import ResumesPage from "./pages/ResumesPage";

// The chart library is large, so pages with charts load only when they are opened.
const MatchPage = lazy(() => import("./pages/MatchPage"));
const HistoryPage = lazy(() => import("./pages/HistoryPage"));
const GapsPage = lazy(() => import("./pages/GapsPage"));

export function App() {
  return (
    <Routes>
      <Route element={<RequireLogout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>
      <Route element={<RequireLogin />}>
        <Route element={<Layout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/resumes" element={<ResumesPage />} />
          <Route path="/resumes/:resumeId" element={<ResumePage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/jobs/:jobId" element={<JobPage />} />
          <Route path="/matches" element={<HistoryPage />} />
          <Route path="/matches/:jobId/:resumeId" element={<MatchPage />} />
          <Route path="/gaps" element={<GapsPage />} />
          <Route path="/interviews" element={<InterviewsPage />} />
          <Route path="/interviews/new" element={<InterviewStartPage />} />
          <Route path="/interviews/:interviewId" element={<InterviewPage />} />
          <Route path="/interviews/:interviewId/report" element={<InterviewReportPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
