import { Suspense, lazy, type ComponentType } from "react";
import { createBrowserRouter } from "react-router-dom";

import { PublicLayout } from "@/app/layouts/PublicLayout";
import { ProtectedRoute } from "@/features/auth/ProtectedRoute";

function lazyPage<T extends Record<string, ComponentType>>(
  loader: () => Promise<T>,
  exportName: keyof T
) {
  return lazy(async () => {
    const mod = await loader();
    return { default: mod[exportName] };
  });
}

const AboutPage = lazyPage(() => import("@/pages/AboutPage"), "AboutPage");
const AdminPage = lazyPage(() => import("@/pages/AdminPage"), "AdminPage");
const ChallengesPage = lazyPage(() => import("@/pages/ChallengesPage"), "ChallengesPage");
const CollegesPage = lazyPage(() => import("@/pages/CollegesPage"), "CollegesPage");
const DashboardPage = lazyPage(() => import("@/pages/DashboardPage"), "DashboardPage");
const DiscoverPage = lazyPage(() => import("@/pages/DiscoverPage"), "DiscoverPage");
const ExploreSkillsPage = lazyPage(() => import("@/pages/ExploreSkillsPage"), "ExploreSkillsPage");
const ForgotPasswordPage = lazyPage(() => import("@/pages/ForgotPasswordPage"), "ForgotPasswordPage");
const GoogleCallbackPage = lazyPage(() => import("@/pages/GoogleCallbackPage"), "GoogleCallbackPage");
const HowItWorksPage = lazyPage(() => import("@/pages/HowItWorksPage"), "HowItWorksPage");
const LandingPage = lazyPage(() => import("@/pages/LandingPage"), "LandingPage");
const LearningSessionsPage = lazyPage(() => import("@/pages/LearningSessionsPage"), "LearningSessionsPage");
const MessagesPage = lazyPage(() => import("@/pages/MessagesPage"), "MessagesPage");
const MyGrowthPage = lazyPage(() => import("@/pages/MyGrowthPage"), "MyGrowthPage");
const MyLearningPage = lazyPage(() => import("@/pages/MyLearningPage"), "MyLearningPage");
const NotFoundPage = lazyPage(() => import("@/pages/NotFoundPage"), "NotFoundPage");
const NotificationsPage = lazyPage(() => import("@/pages/NotificationsPage"), "NotificationsPage");
const OnboardingPage = lazyPage(() => import("@/pages/OnboardingPage"), "OnboardingPage");
const PortfolioPage = lazyPage(() => import("@/pages/PortfolioPage"), "PortfolioPage");
const PrivacyPolicyPage = lazyPage(() => import("@/pages/PrivacyPolicyPage"), "PrivacyPolicyPage");
const ProfileEditPage = lazyPage(() => import("@/pages/ProfileEditPage"), "ProfileEditPage");
const PublicProfilePage = lazyPage(() => import("@/pages/PublicProfilePage"), "PublicProfilePage");
const QuickHelpPage = lazyPage(() => import("@/pages/QuickHelpPage"), "QuickHelpPage");
const RegisterPage = lazyPage(() => import("@/pages/RegisterPage"), "RegisterPage");
const RequestsPage = lazyPage(() => import("@/pages/RequestsPage"), "RequestsPage");
const ResetPasswordPage = lazyPage(() => import("@/pages/ResetPasswordPage"), "ResetPasswordPage");
const ReviewsPage = lazyPage(() => import("@/pages/ReviewsPage"), "ReviewsPage");
const SessionsPage = lazyPage(() => import("@/pages/SessionsPage"), "SessionsPage");
const SettingsPage = lazyPage(() => import("@/pages/SettingsPage"), "SettingsPage");
const SignInPage = lazyPage(() => import("@/pages/SignInPage"), "SignInPage");
const TermsPage = lazyPage(() => import("@/pages/TermsPage"), "TermsPage");
const UnauthorizedPage = lazyPage(() => import("@/pages/UnauthorizedPage"), "UnauthorizedPage");
const VerifyEmailPage = lazyPage(() => import("@/pages/VerifyEmailPage"), "VerifyEmailPage");
const WalletPage = lazyPage(() => import("@/pages/WalletPage"), "WalletPage");

function withSuspense(node: React.ReactNode) {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-4" aria-busy="true">
          <div className="h-10 w-64 animate-pulse rounded-xl bg-muted" />
          <div className="h-32 w-full animate-pulse rounded-2xl bg-muted/80" />
          <div className="h-32 w-full animate-pulse rounded-2xl bg-muted/60" />
        </div>
      }
    >
      {node}
    </Suspense>
  );
}

export const router = createBrowserRouter([
  {
    element: <PublicLayout />,
    children: [
      { path: "/", element: withSuspense(<LandingPage />) },
      { path: "/sign-in", element: withSuspense(<SignInPage />) },
      { path: "/register", element: withSuspense(<RegisterPage />) },
      { path: "/forgot-password", element: withSuspense(<ForgotPasswordPage />) },
      { path: "/reset-password", element: withSuspense(<ResetPasswordPage />) },
      { path: "/verify-email", element: withSuspense(<VerifyEmailPage />) },
      { path: "/auth/google/callback", element: withSuspense(<GoogleCallbackPage />) },
      { path: "/discover", element: withSuspense(<DiscoverPage />) },
      { path: "/skills", element: withSuspense(<ExploreSkillsPage />) },
      { path: "/quick-help", element: withSuspense(<QuickHelpPage />) },
      { path: "/colleges", element: withSuspense(<CollegesPage />) },
      { path: "/u/:username", element: withSuspense(<PublicProfilePage />) },
      { path: "/portfolio/:username", element: withSuspense(<PortfolioPage />) },
      { path: "/about", element: withSuspense(<AboutPage />) },
      { path: "/how-it-works", element: withSuspense(<HowItWorksPage />) },
      { path: "/privacy", element: withSuspense(<PrivacyPolicyPage />) },
      { path: "/terms", element: withSuspense(<TermsPage />) },
      { path: "/unauthorized", element: withSuspense(<UnauthorizedPage />) },
      {
        element: <ProtectedRoute />,
        children: [
          { path: "/dashboard", element: withSuspense(<DashboardPage />) },
          { path: "/home", element: withSuspense(<DashboardPage />) },
          { path: "/learning", element: withSuspense(<MyLearningPage />) },
          { path: "/requests", element: withSuspense(<RequestsPage />) },
          { path: "/learning-sessions", element: withSuspense(<LearningSessionsPage />) },
          { path: "/messages", element: withSuspense(<MessagesPage />) },
          { path: "/notifications", element: withSuspense(<NotificationsPage />) },
          { path: "/growth", element: withSuspense(<MyGrowthPage />) },
          { path: "/wallet", element: withSuspense(<WalletPage />) },
          { path: "/portfolio", element: withSuspense(<PortfolioPage />) },
          { path: "/reviews", element: withSuspense(<ReviewsPage />) },
          { path: "/challenges", element: withSuspense(<ChallengesPage />) },
          { path: "/onboarding", element: withSuspense(<OnboardingPage />) },
          { path: "/profile/edit", element: withSuspense(<ProfileEditPage />) },
          { path: "/settings", element: withSuspense(<SettingsPage />) },
          { path: "/settings/privacy", element: withSuspense(<SettingsPage />) },
          { path: "/sessions", element: withSuspense(<SessionsPage />) },
          { path: "/security", element: withSuspense(<SessionsPage />) },
        ],
      },
      {
        element: <ProtectedRoute allowedRoles={["moderator", "admin"]} />,
        children: [
          { path: "/mod", element: withSuspense(<AdminPage />) },
          { path: "/mod/reports", element: withSuspense(<AdminPage />) },
          { path: "/mod/disputes", element: withSuspense(<AdminPage />) },
          { path: "/mod/content", element: withSuspense(<AdminPage />) },
          { path: "/mod/safety", element: withSuspense(<AdminPage />) },
          { path: "/mod/audit", element: withSuspense(<AdminPage />) },
        ],
      },
      {
        element: <ProtectedRoute allowedRoles={["admin", "moderator"]} />,
        children: [
          { path: "/admin", element: withSuspense(<AdminPage />) },
          { path: "/admin/students", element: withSuspense(<AdminPage />) },
          { path: "/admin/colleges", element: withSuspense(<AdminPage />) },
          { path: "/admin/skills", element: withSuspense(<AdminPage />) },
          { path: "/admin/reports", element: withSuspense(<AdminPage />) },
          { path: "/admin/disputes", element: withSuspense(<AdminPage />) },
          { path: "/admin/ledger", element: withSuspense(<AdminPage />) },
          { path: "/admin/analytics", element: withSuspense(<AdminPage />) },
          { path: "/admin/settings", element: withSuspense(<AdminPage />) },
          { path: "/admin/audit", element: withSuspense(<AdminPage />) },
        ],
      },
      { path: "*", element: withSuspense(<NotFoundPage />) },
    ],
  },
]);
