import { Route, Routes } from "react-router";
import { RequireAdmin, RequireLogin, RequireLogout } from "./auth/guards";
import { FocusLayout, Layout } from "./components/Layout";
import AdminApplicationPage from "./pages/AdminApplicationPage";
import AdminApplicationsPage from "./pages/AdminApplicationsPage";
import AdminJobPage from "./pages/AdminJobPage";
import AdminJobsPage from "./pages/AdminJobsPage";
import AdminQuestionPage from "./pages/AdminQuestionPage";
import AdminQuestionsPage from "./pages/AdminQuestionsPage";
import ApplicationsPage from "./pages/ApplicationsPage";
import ApplyPage from "./pages/ApplyPage";
import ConfirmEmailPage from "./pages/ConfirmEmailPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import GapsPage from "./pages/GapsPage";
import HistoryPage from "./pages/HistoryPage";
import HomePage from "./pages/HomePage";
import InterviewPage from "./pages/InterviewPage";
import InterviewReportPage from "./pages/InterviewReportPage";
import InterviewsPage from "./pages/InterviewsPage";
import InterviewStartPage from "./pages/InterviewStartPage";
import JobPage from "./pages/JobPage";
import JobsPage from "./pages/JobsPage";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import MatchPage from "./pages/MatchPage";
import NotFoundPage from "./pages/NotFoundPage";
import PracticePage from "./pages/PracticePage";
import PracticeTestPage from "./pages/PracticeTestPage";
import PrivacyPage from "./pages/PrivacyPage";
import ProfilePage from "./pages/ProfilePage";
import RegisterPage from "./pages/RegisterPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import ResumePage from "./pages/ResumePage";
import ResumesPage from "./pages/ResumesPage";
import TermsPage from "./pages/TermsPage";

export function App() {
  return (
    <Routes>
      <Route element={<RequireLogout />}>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      </Route>
      {/* Opened from an email, by somebody who may or may not be logged in here. */}
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/confirm-email" element={<ConfirmEmailPage />} />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route element={<RequireLogin />}>
        <Route element={<Layout />}>
          <Route path="/dashboard" element={<HomePage />} />
          <Route path="/resumes" element={<ResumesPage />} />
          <Route path="/resumes/:resumeId" element={<ResumePage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/jobs/:jobId" element={<JobPage />} />
          <Route path="/jobs/:jobId/apply" element={<ApplyPage />} />
          <Route path="/applications" element={<ApplicationsPage />} />
          <Route path="/matches" element={<HistoryPage />} />
          <Route path="/matches/:jobId/:resumeId" element={<MatchPage />} />
          <Route path="/gaps" element={<GapsPage />} />
          <Route path="/interviews" element={<InterviewsPage />} />
          <Route path="/interviews/new" element={<InterviewStartPage />} />
          <Route path="/interviews/:interviewId/report" element={<InterviewReportPage />} />
          <Route path="/practice" element={<PracticePage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route element={<RequireAdmin />}>
            <Route path="/admin/jobs" element={<AdminJobsPage />} />
            <Route path="/admin/jobs/:jobId" element={<AdminJobPage />} />
            <Route path="/admin/applications" element={<AdminApplicationsPage />} />
            <Route path="/admin/applications/:applicationId" element={<AdminApplicationPage />} />
            <Route path="/admin/questions" element={<AdminQuestionsPage />} />
            <Route path="/admin/questions/:questionId" element={<AdminQuestionPage />} />
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Route>
        <Route element={<FocusLayout />}>
          <Route path="/interviews/:interviewId" element={<InterviewPage />} />
          <Route path="/practice/:testId" element={<PracticeTestPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
