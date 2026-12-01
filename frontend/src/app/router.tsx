import { createBrowserRouter } from "react-router-dom";

import { PublicLayout } from "@/app/layouts/PublicLayout";
import { ProtectedRoute } from "@/features/auth/ProtectedRoute";
import { AboutPage } from "@/pages/AboutPage";
import { AdminPage } from "@/pages/AdminPage";
import { ChallengesPage } from "@/pages/ChallengesPage";
import { CollegesPage } from "@/pages/CollegesPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { DiscoverPage } from "@/pages/DiscoverPage";
import { ExploreSkillsPage } from "@/pages/ExploreSkillsPage";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { GoogleCallbackPage } from "@/pages/GoogleCallbackPage";
import { HowItWorksPage } from "@/pages/HowItWorksPage";
import { LandingPage } from "@/pages/LandingPage";
import { LearningSessionsPage } from "@/pages/LearningSessionsPage";
import { MessagesPage } from "@/pages/MessagesPage";
import { MyGrowthPage } from "@/pages/MyGrowthPage";
import { MyLearningPage } from "@/pages/MyLearningPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { OnboardingPage } from "@/pages/OnboardingPage";
import { PortfolioPage } from "@/pages/PortfolioPage";
import { PrivacyPolicyPage } from "@/pages/PrivacyPolicyPage";
import { ProfileEditPage } from "@/pages/ProfileEditPage";
import { PublicProfilePage } from "@/pages/PublicProfilePage";
import { QuickHelpPage } from "@/pages/QuickHelpPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { RequestsPage } from "@/pages/RequestsPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { ReviewsPage } from "@/pages/ReviewsPage";
import { SessionsPage } from "@/pages/SessionsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SignInPage } from "@/pages/SignInPage";
import { TermsPage } from "@/pages/TermsPage";
import { UnauthorizedPage } from "@/pages/UnauthorizedPage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";
import { WalletPage } from "@/pages/WalletPage";

export const router = createBrowserRouter([
  {
    element: <PublicLayout />,
    children: [
      { path: "/", element: <LandingPage /> },
      { path: "/sign-in", element: <SignInPage /> },
      { path: "/register", element: <RegisterPage /> },
      { path: "/forgot-password", element: <ForgotPasswordPage /> },
      { path: "/reset-password", element: <ResetPasswordPage /> },
      { path: "/verify-email", element: <VerifyEmailPage /> },
      { path: "/auth/google/callback", element: <GoogleCallbackPage /> },
      { path: "/discover", element: <DiscoverPage /> },
      { path: "/skills", element: <ExploreSkillsPage /> },
      { path: "/quick-help", element: <QuickHelpPage /> },
      { path: "/colleges", element: <CollegesPage /> },
      { path: "/u/:username", element: <PublicProfilePage /> },
      { path: "/portfolio/:username", element: <PortfolioPage /> },
      { path: "/about", element: <AboutPage /> },
      { path: "/how-it-works", element: <HowItWorksPage /> },
      { path: "/privacy", element: <PrivacyPolicyPage /> },
      { path: "/terms", element: <TermsPage /> },
      { path: "/unauthorized", element: <UnauthorizedPage /> },
      {
        element: <ProtectedRoute />,
        children: [
          { path: "/dashboard", element: <DashboardPage /> },
          { path: "/home", element: <DashboardPage /> },
          { path: "/learning", element: <MyLearningPage /> },
          { path: "/requests", element: <RequestsPage /> },
          { path: "/learning-sessions", element: <LearningSessionsPage /> },
          { path: "/messages", element: <MessagesPage /> },
          { path: "/notifications", element: <NotificationsPage /> },
          { path: "/growth", element: <MyGrowthPage /> },
          { path: "/wallet", element: <WalletPage /> },
          { path: "/portfolio", element: <PortfolioPage /> },
          { path: "/reviews", element: <ReviewsPage /> },
          { path: "/challenges", element: <ChallengesPage /> },
          { path: "/onboarding", element: <OnboardingPage /> },
          { path: "/profile/edit", element: <ProfileEditPage /> },
          { path: "/settings", element: <SettingsPage /> },
          { path: "/settings/privacy", element: <SettingsPage /> },
          { path: "/sessions", element: <SessionsPage /> },
          { path: "/security", element: <SessionsPage /> },
        ],
      },
      {
        element: <ProtectedRoute allowedRoles={["moderator", "admin"]} />,
        children: [
          { path: "/mod", element: <AdminPage /> },
          { path: "/mod/reports", element: <AdminPage /> },
          { path: "/mod/disputes", element: <AdminPage /> },
          { path: "/mod/content", element: <AdminPage /> },
          { path: "/mod/safety", element: <AdminPage /> },
          { path: "/mod/audit", element: <AdminPage /> },
        ],
      },
      {
        element: <ProtectedRoute allowedRoles={["admin", "moderator"]} />,
        children: [
          { path: "/admin", element: <AdminPage /> },
          { path: "/admin/students", element: <AdminPage /> },
          { path: "/admin/colleges", element: <AdminPage /> },
          { path: "/admin/skills", element: <AdminPage /> },
          { path: "/admin/reports", element: <AdminPage /> },
          { path: "/admin/disputes", element: <AdminPage /> },
          { path: "/admin/ledger", element: <AdminPage /> },
          { path: "/admin/analytics", element: <AdminPage /> },
          { path: "/admin/settings", element: <AdminPage /> },
          { path: "/admin/audit", element: <AdminPage /> },
        ],
      },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
