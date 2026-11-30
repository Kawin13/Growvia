import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { getSessionMock, onAuthStateChangeMock, signInWithOAuthMock } = vi.hoisted(() => ({
  getSessionMock: vi.fn(),
  onAuthStateChangeMock: vi.fn(() => ({
    data: { subscription: { unsubscribe: vi.fn() } },
  })),
  signInWithOAuthMock: vi.fn(),
}));

vi.mock("@/lib/supabase", () => ({
  isSupabaseConfigured: true,
  getSupabaseClient: () => ({
    auth: {
      getSession: getSessionMock,
      refreshSession: vi.fn().mockResolvedValue({ data: { session: null }, error: null }),
      onAuthStateChange: onAuthStateChangeMock,
      signInWithOAuth: signInWithOAuthMock,
      exchangeCodeForSession: vi.fn().mockResolvedValue({ data: { session: null }, error: null }),
      signOut: vi.fn().mockResolvedValue({ error: null }),
    },
    from: () => ({
      select: () => ({
        eq: () => ({
          maybeSingle: vi.fn().mockResolvedValue({ data: null, error: null }),
        }),
      }),
    }),
  }),
}));

import { PublicLayout } from "@/app/layouts/PublicLayout";
import { AuthProvider } from "@/features/auth/auth-context";
import { ProtectedRoute } from "@/features/auth/ProtectedRoute";
import { apiClient, ensureAccessToken, setAccessToken } from "@/lib/api-client";
import { AboutPage } from "@/pages/AboutPage";
import { AdminPage } from "@/pages/AdminPage";
import { ChallengesPage } from "@/pages/ChallengesPage";
import { CollegesPage } from "@/pages/CollegesPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { DiscoverPage } from "@/pages/DiscoverPage";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { GoogleCallbackPage } from "@/pages/GoogleCallbackPage";
import { HowItWorksPage } from "@/pages/HowItWorksPage";
import { LandingPage } from "@/pages/LandingPage";
import { LearningSessionsPage } from "@/pages/LearningSessionsPage";
import { MessagesPage } from "@/pages/MessagesPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { PortfolioPage } from "@/pages/PortfolioPage";
import { PrivacyPolicyPage } from "@/pages/PrivacyPolicyPage";
import { PublicProfilePage } from "@/pages/PublicProfilePage";
import { QuickHelpPage } from "@/pages/QuickHelpPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { RequestsPage } from "@/pages/RequestsPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { SignInPage } from "@/pages/SignInPage";
import { TermsPage } from "@/pages/TermsPage";
import { UnauthorizedPage } from "@/pages/UnauthorizedPage";
import { WalletPage } from "@/pages/WalletPage";

function renderAt(initialEntry: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route element={<PublicLayout />}>
              <Route path="/" element={<LandingPage />} />
              <Route path="/sign-in" element={<SignInPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/forgot-password" element={<ForgotPasswordPage />} />
              <Route path="/reset-password" element={<ResetPasswordPage />} />
              <Route path="/auth/google/callback" element={<GoogleCallbackPage />} />
              <Route path="/discover" element={<DiscoverPage />} />
              <Route path="/quick-help" element={<QuickHelpPage />} />
              <Route path="/colleges" element={<CollegesPage />} />
              <Route path="/u/:username" element={<PublicProfilePage />} />
              <Route path="/portfolio/:username" element={<PortfolioPage />} />
              <Route path="/about" element={<AboutPage />} />
              <Route path="/how-it-works" element={<HowItWorksPage />} />
              <Route path="/privacy" element={<PrivacyPolicyPage />} />
              <Route path="/terms" element={<TermsPage />} />
              <Route path="/unauthorized" element={<UnauthorizedPage />} />
              <Route element={<ProtectedRoute />}>
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/requests" element={<RequestsPage />} />
                <Route path="/learning-sessions" element={<LearningSessionsPage />} />
                <Route path="/messages" element={<MessagesPage />} />
                <Route path="/wallet" element={<WalletPage />} />
                <Route path="/portfolio" element={<PortfolioPage />} />
                <Route path="/challenges" element={<ChallengesPage />} />
                <Route path="/notifications" element={<NotificationsPage />} />
              </Route>
              <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
                <Route path="/admin" element={<AdminPage />} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe("Growvia Phase 2 Routes, Auth Forms & Protected Guards", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getSessionMock.mockResolvedValue({ data: { session: null } });
  });

  it("renders landing page with Growvia branding and tagline", async () => {
    renderAt("/");
    expect(screen.getByText(/Learn real skills from peers/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Connect\. Learn\. Evolve\./i).length).toBeGreaterThan(0);
    await waitFor(() => expect(getSessionMock).toHaveBeenCalled());
  });

  it("renders Sign In & Register with Google button and Zod validation", async () => {
    renderAt("/sign-in");
    expect(screen.getByRole("button", { name: /Continue with Google/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Forgot password\?/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Sign In$/i }));
    await waitFor(() => {
      expect(screen.getByText(/Enter a valid email address\./i)).toBeInTheDocument();
      expect(screen.getByText(/Password is required\./i)).toBeInTheDocument();
    });

    renderAt("/register");
    fireEvent.click(screen.getByRole("button", { name: /Create Student Account/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/Full name must be at least 2 characters\./i)
      ).toBeInTheDocument();
    });
  });

  it("redirects unauthenticated users from protected dashboard to sign-in", async () => {
    renderAt("/dashboard");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Sign in to Growvia/i })).toBeInTheDocument();
    });
  });

  it("redirects non-admin authenticated student away from admin route", async () => {
    getSessionMock.mockResolvedValueOnce({
      data: {
        session: {
          access_token: "supabase-jwt",
          user: {
            id: "u1",
            email: "student@college.ac.in",
            app_metadata: { providers: ["google"] },
            user_metadata: { full_name: "Student One" },
            created_at: new Date().toISOString(),
          },
        },
      },
    });
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        id: "u1",
        email: "student@college.ac.in",
        username: "student1",
        full_name: "Student One",
        avatar_url: null,
        role: "student",
        college_id: null,
        college_name: "IIT Madras",
        degree: null,
        branch: null,
        current_academic_year: null,
        graduation_year: null,
        city: null,
        state: null,
        preferred_language: "English",
        bio: null,
        learning_goals: null,
        preferred_learning_format: "one_on_one",
        weekly_availability_hours: 4,
        availability_notes: null,
        profile_visibility: "public",
        is_active: true,
        email_verified: true,
        college_verified: false,
        onboarding_completed: true,
        has_password: false,
        google_linked: true,
        skills_offered: [],
        skills_wanted: [],
        created_at: new Date().toISOString(),
      },
    });

    renderAt("/admin");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Access Denied/i })).toBeInTheDocument();
    });
  });

  it("renders forgot-password and reset-password flows cleanly", async () => {
    renderAt("/forgot-password");
    expect(screen.getByRole("heading", { name: /Reset your password/i })).toBeInTheDocument();

    renderAt("/reset-password?code=sample_code");
    expect(screen.getByRole("heading", { name: /Choose a new password/i })).toBeInTheDocument();
    await waitFor(() => expect(getSessionMock).toHaveBeenCalled());
  });

  it("completes Google OAuth callback without duplicate PKCE exchange when session exists", async () => {
    const activeSession = {
      access_token: "supabase-jwt",
      user: {
        id: "u1",
        email: "kawindharmaraj@gmail.com",
        app_metadata: { providers: ["google"] },
        user_metadata: { full_name: "Kawin 13" },
        created_at: new Date().toISOString(),
      },
    };
    getSessionMock.mockResolvedValue({ data: { session: activeSession } });
    vi.spyOn(apiClient, "get").mockResolvedValue({
      data: {
        id: "u1",
        email: "kawindharmaraj@gmail.com",
        username: "kawindharmaraj",
        full_name: "Kawin 13",
        avatar_url: null,
        role: "student",
        college_id: null,
        college_name: null,
        degree: null,
        branch: null,
        current_academic_year: null,
        graduation_year: null,
        city: null,
        state: null,
        preferred_language: "English",
        bio: null,
        learning_goals: null,
        preferred_learning_format: "one_on_one",
        weekly_availability_hours: 4,
        availability_notes: null,
        profile_visibility: "public",
        is_active: true,
        email_verified: true,
        college_verified: false,
        onboarding_completed: false,
        has_password: false,
        google_linked: true,
        skills_offered: [],
        skills_wanted: [],
        created_at: new Date().toISOString(),
      },
    });

    renderAt("/auth/google/callback?code=already_consumed_code");
    await waitFor(() => {
      expect(screen.queryByText(/PKCE code verifier not found/i)).not.toBeInTheDocument();
    });
  });

  it("renders public student profile without exposing private email", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        id: "u2",
        username: "ananya_iitm",
        full_name: "Ananya Iyer",
        avatar_url: null,
        college_id: "c1",
        college_name: "Indian Institute of Technology Madras",
        college_verified: true,
        degree: "B.Tech",
        branch: "Computer Science",
        current_academic_year: 3,
        graduation_year: 2027,
        city: "Chennai",
        state: "Tamil Nadu",
        preferred_language: "English",
        bio: "Distributed systems learner.",
        learning_goals: "Learn Figma UI systems",
        preferred_learning_format: "one_on_one",
        weekly_availability_hours: 5,
        availability_notes: "Weekends",
        profile_visibility: "public",
        skills_offered: [
          {
            id: "us1",
            skill_id: "s1",
            direction: "teach",
            proficiency: "advanced",
            skill: { id: "s1", slug: "python", name: "Python", category: "software_engineering" },
            created_at: new Date().toISOString(),
          },
        ],
        skills_wanted: [],
        verified_contributions_count: 0,
        projects: [],
        average_rating: null,
        reviews_count: 0,
        achievements: ["Verified Email Identity"],
        created_at: new Date().toISOString(),
      },
    });

    renderAt("/u/ananya_iitm");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Ananya Iyer/i })).toBeInTheDocument();
      expect(screen.getByText(/Indian Institute of Technology Madras/i)).toBeInTheDocument();
      expect(screen.getByText(/Python/i)).toBeInTheDocument();
      expect(screen.getByText(/Verified Email Identity/i)).toBeInTheDocument();
    });
  });

  it("renders discovery page with dynamic filters, student cards, and match reasons", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/skills/categories") {
        return {
          data: [
            {
              id: "cat-ai",
              slug: "ai-ml",
              name: "AI and Machine Learning",
              description: "ML & LLMs",
              display_order: 1,
              is_active: true,
            },
          ],
        } as never;
      }
      if (url === "/skills") {
        return {
          data: [
            {
              id: "s-ml",
              slug: "machine-learning",
              name: "Machine Learning",
              category: "ai-ml",
              category_id: "cat-ai",
              is_active: true,
            },
          ],
        } as never;
      }
      if (url === "/colleges/filters") {
        return { data: { states: ["Tamil Nadu"], cities: ["Chennai"] } } as never;
      }
      if (url === "/colleges") {
        return {
          data: {
            items: [
              {
                id: "c1",
                name: "Indian Institute of Technology Madras",
                short_name: "IIT Madras",
                city: "Chennai",
                state: "Tamil Nadu",
                institution_type: "engineering",
                verification_status: "verified",
              },
            ],
            total: 1,
            page: 1,
            page_size: 100,
            total_pages: 1,
          },
        } as never;
      }
      if (url === "/discover/students") {
        return {
          data: {
            items: [
              {
                id: "u-diya",
                username: "diya_m",
                full_name: "Diya Mentor",
                avatar_url: null,
                college_id: "c1",
                college_name: "IIT Madras",
                college_verified: true,
                degree: "M.Tech",
                branch: "Data Science",
                graduation_year: 2027,
                city: "Chennai",
                state: "Tamil Nadu",
                preferred_language: "English",
                preferred_learning_format: "one_on_one",
                weekly_availability_hours: 8,
                availability_notes: null,
                skills_offered: [
                  {
                    id: "us-1",
                    skill_id: "s-ml",
                    direction: "teach",
                    proficiency: "advanced",
                    skill: {
                      id: "s-ml",
                      slug: "machine-learning",
                      name: "Machine Learning",
                      category: "ai-ml",
                    },
                    created_at: new Date().toISOString(),
                  },
                ],
                skills_wanted: [
                  {
                    id: "us-2",
                    skill_id: "s-py",
                    direction: "learn",
                    proficiency: "intermediate",
                    skill: {
                      id: "s-py",
                      slug: "python",
                      name: "Python",
                      category: "programming",
                    },
                    created_at: new Date().toISOString(),
                  },
                ],
                completed_sessions_count: 4,
                average_rating: 4.9,
                reviews_count: 3,
                match_score: 88,
                match_reasons: ["Teaches Machine Learning that you want to learn"],
                last_active_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            page_size: 12,
            total_pages: 1,
          },
        } as never;
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAt("/discover");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Find Students to Learn & Build With/i })).toBeInTheDocument();
      expect(screen.getByText("Diya Mentor")).toBeInTheDocument();
      expect(screen.getByText(/88% Match/i)).toBeInTheDocument();
      expect(screen.getByText(/Teaches Machine Learning that you want to learn/i)).toBeInTheDocument();
      expect(screen.getByText(/4 sessions/i)).toBeInTheDocument();
      expect(screen.getByText(/4.9 \(3\)/i)).toBeInTheDocument();
      expect(screen.getByRole("link", { name: /^Connect$/i })).toHaveAttribute("href", "/u/diya_m");
    });
  });

  it("renders admin skill catalogue manager for admin users", async () => {
    const activeSession = {
      access_token: "admin-token",
      user: {
        id: "admin-1",
        email: "admin@growvia.in",
        app_metadata: { providers: ["email"] },
        user_metadata: { full_name: "Growvia Admin" },
        created_at: new Date().toISOString(),
      },
    };
    getSessionMock.mockResolvedValue({ data: { session: activeSession } });
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me") {
        return {
          data: {
            id: "admin-1",
            email: "admin@growvia.in",
            username: "growvia_admin",
            full_name: "Growvia Admin",
            avatar_url: null,
            role: "admin",
            college_id: null,
            college_name: null,
            degree: null,
            branch: null,
            current_academic_year: null,
            graduation_year: null,
            city: null,
            state: null,
            preferred_language: "English",
            bio: null,
            learning_goals: null,
            preferred_learning_format: "one_on_one",
            weekly_availability_hours: 4,
            availability_notes: null,
            profile_visibility: "public",
            is_active: true,
            email_verified: true,
            college_verified: false,
            onboarding_completed: true,
            has_password: true,
            google_linked: false,
            skills_offered: [],
            skills_wanted: [],
            created_at: new Date().toISOString(),
          },
        } as never;
      }
      if (url === "/admin/overview") {
        return {
          data: {
            total_users: 42,
            email_verified_users: 40,
            college_verified_users: 35,
            active_users: 41,
            suspended_users: 1,
            completed_sessions_count: 19,
            pending_requests_count: 4,
            open_disputes_count: 1,
            open_reports_count: 2,
            total_credit_transactions: 64,
            total_credits_circulated: 640,
            pending_college_requests_count: 1,
            viewer_role: "admin",
          },
        } as never;
      }
      if (url === "/admin/users") {
        return {
          data: {
            items: [
              {
                id: "u-st-1",
                username: "bob_student",
                full_name: "Bob Student",
                email: "bob@annauniv.edu",
                role: "student",
                college_id: null,
                college_name: "Anna University",
                city: "Chennai",
                state: "Tamil Nadu",
                is_active: true,
                is_suspended: false,
                email_verified: true,
                college_verified: true,
                onboarding_completed: true,
                credit_balance: 10,
                reports_against_count: 1,
                created_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            page_size: 20,
            total_pages: 1,
          },
        } as never;
      }
      if (url === "/admin/reports?status=open") {
        return {
          data: [
            {
              id: "rep-1",
              reporter_id: "u-alice",
              reporter: {
                id: "u-alice",
                username: "alice_a",
                full_name: "Alice A",
                avatar_url: null,
                college_name: "Anna University",
                college_verified: true,
              },
              target_type: "message",
              target_id: "msg-1",
              target_summary: 'Message: "Spam link"',
              target_owner: {
                id: "u-st-1",
                username: "bob_student",
                full_name: "Bob Student",
                avatar_url: null,
                college_name: "Anna University",
                college_verified: true,
              },
              reason: "Spam link",
              details: null,
              status: "open",
              resolution_note: null,
              reviewed_by: null,
              reviewer: null,
              reviewed_at: null,
              created_at: new Date().toISOString(),
            },
          ],
        } as never;
      }
      if (url === "/admin/moderation-history?limit=40") {
        return {
          data: [
            {
              id: "hist-1",
              entity_type: "content_report",
              entity_id: "rep-old",
              actor_id: "u-admin",
              actor: {
                id: "u-admin",
                username: "growvia_admin",
                full_name: "Growvia Admin",
                avatar_url: null,
                college_name: null,
                college_verified: false,
              },
              action: "resolved",
              from_status: "open",
              to_status: "resolved",
              metadata: {},
              created_at: new Date().toISOString(),
            },
          ],
        } as never;
      }
      if (url === "/admin/colleges") {
        return {
          data: [
            {
              id: "col-1",
              name: "Anna University",
              short_name: "AU",
              city: "Chennai",
              state: "Tamil Nadu",
              institution_type: "university",
              verification_status: "verified",
            },
          ],
        } as never;
      }
      if (url === "/admin/skill-categories?include_inactive=true") {
        return {
          data: [
            {
              id: "cat-apt",
              slug: "aptitude",
              name: "Aptitude",
              description: "Placement drills",
              display_order: 11,
              is_active: true,
            },
          ],
        } as never;
      }
      if (url === "/admin/skills?include_inactive=true") {
        return {
          data: [
            {
              id: "sk-quant",
              slug: "quantitative-aptitude",
              name: "Quantitative Aptitude",
              category: "aptitude",
              category_id: "cat-apt",
              is_active: true,
            },
          ],
        } as never;
      }
      if (url === "/colleges/requests/pending") {
        return { data: [] } as never;
      }
      if (url === "/admin/policy") {
        return {
          data: {
            id: "pol-1",
            default_session_duration_minutes: 30,
            teach_credits_per_session: 10,
            learn_credits_per_session: 10,
            starter_credits: 10,
            updated_at: new Date().toISOString(),
          },
        } as never;
      }
      if (url === "/admin/disputes?status=open") {
        return { data: [] } as never;
      }
      if (url === "/admin/ledger") {
        return {
          data: { items: [], total: 0, page: 1, page_size: 30, total_pages: 1 },
        } as never;
      }
      if (url === "/admin/challenges") {
        return { data: [] } as never;
      }
      if (url === "/admin/challenges/submissions/pending") {
        return { data: [] } as never;
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAt("/admin");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Moderation & Admin Console/i })).toBeInTheDocument();
      expect(screen.getByText(/Student Governance \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Moderation Reports Queue \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Moderation & Audit History/i)).toBeInTheDocument();
      expect(screen.getByText(/College Verification & Duplicate Merge/i)).toBeInTheDocument();
      expect(screen.getByText(/Skill Categories \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Skills Catalogue \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText("Quantitative Aptitude")).toBeInTheDocument();
    });
  });

  it("renders Quick Help board and Learning Requests hub", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/skills") {
        return {
          data: [
            {
              id: "s-java",
              slug: "java",
              name: "Java",
              category: "programming",
              is_active: true,
            },
          ],
        } as never;
      }
      if (url === "/quick-help") {
        return {
          data: {
            items: [
              {
                id: "qh-1",
                requester_id: "u-other",
                requester: {
                  id: "u-other",
                  username: "meera_q",
                  full_name: "Meera Student",
                  avatar_url: null,
                  college_name: "IIT Madras",
                  college_verified: true,
                },
                skill_id: "s-java",
                skill: { id: "s-java", slug: "java", name: "Java", category: "programming" },
                title: "I need help understanding Java inheritance.",
                description: "Struggling with super() and method overriding.",
                difficulty_level: "beginner",
                preferred_format: "one_on_one",
                preferred_date: null,
                availability_notes: "Weekdays 7 PM",
                attachment_url: null,
                expires_at: new Date(Date.now() + 86400000).toISOString(),
                status: "open",
                credit_cost: 0,
                accepted_interest_id: null,
                accepted_helper_id: null,
                interests_count: 1,
                interests: [],
                viewer_has_expressed_interest: false,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            page_size: 12,
            total_pages: 1,
          },
        } as never;
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAt("/quick-help");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Quick Help Requests/i })).toBeInTheDocument();
      expect(screen.getByText(/I need help understanding Java inheritance\./i)).toBeInTheDocument();
      expect(screen.getByText(/By Meera Student/i)).toBeInTheDocument();
    });
  });

  it("renders Learning Requests and Notifications hub for authenticated student", async () => {
    const activeSession = {
      access_token: "student-token",
      user: {
        id: "u-mentor",
        email: "mentor@iitm.ac.in",
        app_metadata: { providers: ["email"] },
        user_metadata: { full_name: "Arjun Mentor" },
        created_at: new Date().toISOString(),
      },
    };
    getSessionMock.mockResolvedValue({ data: { session: activeSession } });
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me") {
        return {
          data: {
            id: "u-mentor",
            email: "mentor@iitm.ac.in",
            username: "arjun_m",
            full_name: "Arjun Mentor",
            avatar_url: null,
            role: "student",
            college_id: null,
            college_name: "IIT Madras",
            degree: null,
            branch: null,
            current_academic_year: null,
            graduation_year: null,
            city: null,
            state: null,
            preferred_language: "English",
            bio: null,
            learning_goals: null,
            preferred_learning_format: "one_on_one",
            weekly_availability_hours: 4,
            availability_notes: null,
            profile_visibility: "public",
            is_active: true,
            email_verified: true,
            college_verified: false,
            onboarding_completed: true,
            credit_balance: 10,
            has_password: true,
            google_linked: false,
            skills_offered: [],
            skills_wanted: [],
            created_at: new Date().toISOString(),
          },
        } as never;
      }
      if (url === "/learning-requests") {
        return {
          data: {
            items: [
              {
                id: "lr-1",
                requester_id: "u-learner",
                mentor_id: "u-mentor",
                requester: {
                  id: "u-learner",
                  username: "riya_l",
                  full_name: "Riya Learner",
                  avatar_url: null,
                  college_name: "IIT Madras",
                  college_verified: true,
                },
                mentor: null,
                skill_id: "s-java",
                skill: { id: "s-java", slug: "java", name: "Java", category: "programming" },
                quick_help_id: null,
                skill_session_id: null,
                title: "Java Inheritance Walkthrough",
                description: "Please help with OOP basics.",
                difficulty_level: "beginner",
                preferred_format: "one_on_one",
                preferred_date: null,
                scheduled_start: null,
                session_duration_minutes: 60,
                meeting_link: null,
                status: "pending",
                credit_cost: 2,
                expires_at: new Date(Date.now() + 86400000).toISOString(),
                learner_confirmed_completion: false,
                mentor_confirmed_completion: false,
                completion_requested_by: null,
                rejection_reason: null,
                cancellation_reason: null,
                dispute_reason: null,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            page_size: 20,
            total_pages: 1,
          },
        } as never;
      }
      if (url === "/notifications") {
        return {
          data: {
            items: [],
            unread_count: 1,
            total: 1,
            page: 1,
            page_size: 20,
          },
        } as never;
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAt("/requests");
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Learning Requests & Notifications/i })
      ).toBeInTheDocument();
      expect(screen.getByText("Java Inheritance Walkthrough")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Accept/i })).toBeInTheDocument();
      expect(screen.getByText(/Notifications \(1\)/i)).toBeInTheDocument();
    });
  });

  it("renders Learning Sessions scheduler and real-time Messages workspace", async () => {
    const activeSession = {
      access_token: "student-token",
      user: {
        id: "u-learner",
        email: "learner@iitm.ac.in",
        app_metadata: { providers: ["email"] },
        user_metadata: { full_name: "Ananya Learner" },
        created_at: new Date().toISOString(),
      },
    };
    getSessionMock.mockResolvedValue({ data: { session: activeSession } });

    class MockWebSocket {
      static OPEN = 1;
      readyState = 1;
      onopen: (() => void) | null = null;
      onmessage: ((e: { data: string }) => void) | null = null;
      onclose: (() => void) | null = null;
      constructor() {
        setTimeout(() => this.onopen?.(), 0);
      }
      send() {}
      close() {}
    }
    vi.stubGlobal("WebSocket", MockWebSocket);

    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me") {
        return {
          data: {
            id: "u-learner",
            email: "learner@iitm.ac.in",
            username: "ananya_l",
            full_name: "Ananya Learner",
            avatar_url: null,
            role: "student",
            college_id: null,
            college_name: "IIT Madras",
            degree: null,
            branch: null,
            current_academic_year: null,
            graduation_year: null,
            city: null,
            state: null,
            preferred_language: "English",
            bio: null,
            learning_goals: null,
            preferred_learning_format: "one_on_one",
            weekly_availability_hours: 4,
            availability_notes: null,
            profile_visibility: "public",
            is_active: true,
            email_verified: true,
            college_verified: false,
            onboarding_completed: true,
            credit_balance: 10,
            has_password: true,
            google_linked: false,
            skills_offered: [],
            skills_wanted: [],
            created_at: new Date().toISOString(),
          },
        } as never;
      }
      if (url === "/messages/conversations") {
        return {
          data: [
            {
              id: "conv-1",
              kind: "session",
              participant_a_id: "u-learner",
              participant_b_id: "u-mentor",
              peer: {
                id: "u-mentor",
                username: "sid_m",
                full_name: "Siddharth Mentor",
                avatar_url: null,
                college_name: "IIT Madras",
                college_verified: true,
              },
              session_id: "sess-1",
              last_message_at: new Date().toISOString(),
              last_message_preview: "See you at 5 PM!",
              unread_count: 1,
              created_at: new Date().toISOString(),
            },
          ],
        } as never;
      }
      if (url === "/messages/conversations/conv-1/messages") {
        return {
          data: {
            items: [
              {
                id: "msg-1",
                conversation_id: "conv-1",
                sender_id: "u-mentor",
                sender: null,
                body: "See you at 5 PM!",
                attachment_id: null,
                attachment_url: null,
                attachment_name: null,
                attachment_mime: null,
                attachment_size_bytes: null,
                is_read: false,
                read_at: null,
                created_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            page_size: 100,
            total_pages: 1,
          },
        } as never;
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAt("/messages");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Messages/i })).toBeInTheDocument();
      expect(screen.getAllByText("Siddharth Mentor").length).toBeGreaterThan(0);
      expect(screen.getAllByText(/See you at 5 PM!/i).length).toBeGreaterThan(0);
    });
    vi.unstubAllGlobals();
  });

  it("renders non-monetary Skill Credit Wallet & Ledger history for student", async () => {
    const activeSession = {
      access_token: "student-token",
      user: {
        id: "u-learner",
        email: "learner@iitm.ac.in",
        app_metadata: { providers: ["email"] },
        user_metadata: { full_name: "Ananya Learner" },
        created_at: new Date().toISOString(),
      },
    };
    getSessionMock.mockResolvedValue({ data: { session: activeSession } });
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me") {
        return {
          data: {
            id: "u-learner",
            email: "learner@iitm.ac.in",
            username: "ananya_l",
            full_name: "Ananya Learner",
            avatar_url: null,
            role: "student",
            college_id: null,
            college_name: "IIT Madras",
            degree: null,
            branch: null,
            current_academic_year: null,
            graduation_year: null,
            city: null,
            state: null,
            preferred_language: "English",
            bio: null,
            learning_goals: null,
            preferred_learning_format: "one_on_one",
            weekly_availability_hours: 4,
            availability_notes: null,
            profile_visibility: "public",
            is_active: true,
            email_verified: true,
            college_verified: false,
            onboarding_completed: true,
            credit_balance: 10,
            has_password: true,
            google_linked: false,
            skills_offered: [],
            skills_wanted: [],
            created_at: new Date().toISOString(),
          },
        } as never;
      }
      if (url === "/wallet/me") {
        return {
          data: {
            id: "wal-1",
            user_id: "u-learner",
            available_balance: 10,
            held_balance: 10,
            total_earned: 20,
            total_spent: 10,
            pending_transactions_count: 1,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          },
        } as never;
      }
      if (url === "/wallet/policy") {
        return {
          data: {
            id: "pol-1",
            default_session_duration_minutes: 30,
            teach_credits_per_session: 10,
            learn_credits_per_session: 10,
            starter_credits: 10,
            updated_at: new Date().toISOString(),
          },
        } as never;
      }
      if (url === "/wallet/me/transactions") {
        return {
          data: {
            items: [
              {
                id: "tx-1",
                wallet_id: "wal-1",
                counterpart_wallet_id: null,
                transaction_type: "hold",
                amount: 10,
                balance_delta: -10,
                held_delta: 10,
                balance_after: 10,
                held_after: 10,
                reference_session_id: "sess-1",
                reference_request_id: null,
                status: "pending",
                description: "Hold for FastAPI Workshop",
                reason: null,
                idempotency_key: "hold:sess:sess-1",
                actor_id: "u-learner",
                created_at: new Date().toISOString(),
                completed_at: null,
              },
            ],
            total: 1,
            page: 1,
            page_size: 20,
            total_pages: 1,
          },
        } as never;
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAt("/wallet");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Skill Credit Wallet/i })).toBeInTheDocument();
      expect(screen.getByText(/no monetary value/i)).toBeInTheDocument();
      expect(screen.getByText(/Hold for FastAPI Workshop/i)).toBeInTheDocument();
      expect(screen.getByText(/Standard 30-minute session/i)).toBeInTheDocument();
    });
  });

  it("hydrates missing in-memory Bearer token from Supabase sessionStorage", async () => {
    setAccessToken(null);
    getSessionMock.mockResolvedValueOnce({
      data: { session: { access_token: "hydrated-supabase-jwt" } },
    });
    const token = await ensureAccessToken();
    expect(token).toBe("hydrated-supabase-jwt");
  });

  it("renders public student portfolio with reputation, earned badges, self-reported disclosures & exports", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/portfolio/meera_p8") {
        return {
          data: {
            user_id: "u-meera",
            username: "meera_p8",
            full_name: "Meera Student",
            avatar_url: null,
            college_name: "NIT Surathkal",
            college_verified: true,
            degree: "B.Tech",
            branch: "CSE",
            graduation_year: 2027,
            city: "Mangaluru",
            state: "Karnataka",
            bio: "Systems & backend learner.",
            profile_visibility: "public",
            share_path: "/portfolio/meera_p8",
            skills_offered: [
              {
                id: "us-1",
                skill_id: "sk-py",
                direction: "teach",
                proficiency: "intermediate",
                skill: {
                  id: "sk-py",
                  slug: "python",
                  name: "Python",
                  category: "programming",
                  is_active: true,
                },
              },
            ],
            skills_wanted: [],
            reputation: {
              user_id: "u-meera",
              reputation_score: 84.5,
              completed_sessions_count: 4,
              teaching_contributions_count: 3,
              learning_sessions_count: 1,
              cancelled_or_disputed_count: 0,
              reliability_rate: 1.0,
              reviews_count: 3,
              average_overall_rating: 4.8,
              average_teaching_quality: 4.9,
              average_communication: 4.7,
              average_reliability: 5.0,
              verified_achievements_count: 3,
              earned_badges_count: 1,
              badges: [
                {
                  id: "ub-1",
                  awarded_at: new Date().toISOString(),
                  evidence: { teaching_contributions_count: 3 },
                  badge: {
                    id: "b-1",
                    slug: "first-contributor",
                    name: "First Contributor",
                    description: "Completed your first verified peer teaching session on Growvia.",
                    criteria_summary: "Complete at least 1 verified teaching session as mentor.",
                    tier: "bronze",
                  },
                },
              ],
            },
            verified_contributions: [
              {
                session_id: "sess-v1",
                title: "Async Python Deep Dive",
                skill_name: "Python",
                duration_minutes: 45,
                completed_at: new Date().toISOString(),
                learner_name: "Rohan NITK",
              },
            ],
            reviews: [
              {
                id: "rev-1",
                session_id: "sess-v1",
                reviewer: {
                  id: "u-rohan",
                  username: "rohan_k",
                  full_name: "Rohan NITK",
                  avatar_url: null,
                  college_name: "NIT Surathkal",
                  college_verified: true,
                },
                rating: 5,
                teaching_quality: 5,
                communication: 5,
                reliability: 5,
                comment: "Very patient mentor!",
                created_at: new Date().toISOString(),
              },
            ],
            items: [
              {
                id: "pi-1",
                user_id: "u-meera",
                item_type: "certification",
                title: "Cloud Foundations Track",
                description: "Self-paced architecture course.",
                organization_or_issuer: "OpenCourseWare",
                external_url: null,
                skill_id: null,
                skill: null,
                achieved_at: "2026-10-01",
                is_public: true,
                verification_status: "self_reported",
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
          },
        } as never;
      }
      if (url === "/reputation/badges") {
        return {
          data: [
            {
              id: "b-1",
              slug: "first-contributor",
              name: "First Contributor",
              description: "Completed your first verified peer teaching session on Growvia.",
              criteria_summary: "Complete at least 1 verified teaching session as mentor.",
              tier: "bronze",
            },
          ],
        } as never;
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAt("/portfolio/meera_p8");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Meera Student" })).toBeInTheDocument();
      expect(screen.getByText(/84\.5/)).toBeInTheDocument();
      expect(screen.getByText("First Contributor")).toBeInTheDocument();
      expect(screen.getByText("Async Python Deep Dive")).toBeInTheDocument();
      expect(screen.getByText("Cloud Foundations Track")).toBeInTheDocument();
      expect(screen.getByText("Self-reported")).toBeInTheDocument();
      expect(screen.getByText(/Python · intermediate \(Self-declared\)/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Download Markdown/i })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Download JSON/i })).toBeInTheDocument();
    });
  });

  it("renders Daily Skill Challenges & Notification Centre with SMTP delivery guard", async () => {
    getSessionMock.mockResolvedValue({
      data: {
        session: {
          access_token: "valid-st-token",
          user: {
            id: "u-st-10",
            email: "rohan@vit.ac.in",
            app_metadata: { providers: ["email"] },
            user_metadata: { full_name: "Rohan Daily" },
            created_at: new Date().toISOString(),
          },
        },
      },
    });
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me") {
        return {
          data: {
            id: "u-st-10",
            email: "rohan@vit.ac.in",
            username: "rohan_10",
            full_name: "Rohan Daily",
            avatar_url: null,
            role: "student",
            college_id: null,
            college_name: "VIT Vellore",
            degree: null,
            branch: null,
            current_academic_year: null,
            graduation_year: null,
            city: null,
            state: null,
            preferred_language: "English",
            bio: null,
            learning_goals: null,
            preferred_learning_format: "one_on_one",
            weekly_availability_hours: 4,
            availability_notes: null,
            profile_visibility: "public",
            is_active: true,
            email_verified: true,
            college_verified: false,
            onboarding_completed: true,
            has_password: true,
            google_linked: false,
            credit_balance: 15,
            skills_offered: [],
            skills_wanted: [],
            created_at: new Date().toISOString(),
          },
        } as never;
      }
      if (url === "/challenges") {
        return {
          data: [
            {
              id: "ch-sql-1",
              title: "SQL Aggregation Drill",
              category: "sql",
              difficulty: "beginner",
              instructions: "Write a query to count active users.",
              evaluation_type: "objective",
              objective_options: null,
              credit_reward: 5,
              status: "published",
              available_from: null,
              available_until: null,
              my_submission: null,
              created_at: new Date().toISOString(),
            },
          ],
        } as never;
      }
      if (url === "/notifications") {
        return {
          data: {
            items: [
              {
                id: "n-10",
                event_type: "challenge_result",
                title: "Challenge reviewed",
                body: "You earned 5 credits.",
                entity_type: "skill_challenge",
                entity_id: "ch-sql-1",
                is_read: false,
                read_at: null,
                created_at: new Date().toISOString(),
              },
            ],
            total: 1,
            unread_count: 1,
          },
        } as never;
      }
      if (url === "/notifications/preferences") {
        return {
          data: {
            in_app_messages: true,
            in_app_sessions: true,
            in_app_requests: true,
            in_app_challenges: true,
            in_app_credits: true,
            email_notifications_enabled: false,
            email_provider_configured: false,
          },
        } as never;
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    const firstRender = renderAt("/challenges");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Skill Challenges/i })).toBeInTheDocument();
      expect(screen.getByText("SQL Aggregation Drill")).toBeInTheDocument();
      expect(screen.getByText(/no forced streaks/i)).toBeInTheDocument();
    });
    firstRender.unmount();

    renderAt("/notifications");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Notification Centre/i })).toBeInTheDocument();
      expect(screen.getByText(/Not Configured/i)).toBeInTheDocument();
      expect(screen.getByText("Challenge reviewed")).toBeInTheDocument();
    });
  });

  it("displays clean fallback alert on network failure without crashing", async () => {
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("Network Error"));
    renderAt("/discover");
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Find Students to Learn & Build With/i })
      ).toBeInTheDocument();
      expect(screen.getByText(/Could not load student discovery results\./i)).toBeInTheDocument();
    });
  });
});
