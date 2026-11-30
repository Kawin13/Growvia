import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Award,
  Bell,
  Calendar,
  CheckCircle2,
  Coins,
  GraduationCap,
  HelpCircle,
  MailWarning,
  MessageSquare,
  Shield,
  Sparkles,
  UserCheck,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth/auth-context";
import { apiClient } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";
import type { DailyDashboardResponse } from "@/types/api";

export function DashboardPage() {
  const { user } = useAuth();

  const dailyQuery = useQuery({
    queryKey: ["dashboard", "daily"],
    enabled: Boolean(user),
    queryFn: async () => {
      const res = await apiClient.get<DailyDashboardResponse>("/dashboard/daily");
      return res.data;
    },
  });

  const resendMutation = useMutation({
    mutationFn: async () => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase && user?.email) {
        await supabase.auth.resend({
          type: "signup",
          email: user.email,
          options: { emailRedirectTo: `${window.location.origin}/verify-email` },
        });
        return { message: "Verification link sent. Please check your inbox." };
      }

      const res = await apiClient.post<{ message: string }>("/auth/verify-email/resend", {
        email: user?.email,
      });
      return res.data;
    },
  });

  if (!user) return null;

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Welcome, {user.full_name}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            @{user.username} · Role: <span className="font-semibold capitalize">{user.role}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" asChild>
            <Link to="/quick-help">Quick Help</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/requests">Requests</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/learning-sessions">Learning Sessions</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/messages">Messages</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/wallet">Credit Wallet</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/portfolio">Portfolio & Badges</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/challenges">Skill Challenges</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/notifications">Notifications</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/u/${user.username}`}>Public Profile</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/profile/edit">Edit Profile & Skills</Link>
          </Button>
          <Button variant="navy" asChild>
            <Link to="/sessions">Security & Sessions</Link>
          </Button>
        </div>
      </div>

      {!user.onboarding_completed && (
        <Alert className="border-emerald-200 bg-emerald-50 text-emerald-950 justify-between flex-col sm:flex-row sm:items-center">
          <div className="flex items-start gap-3">
            <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" aria-hidden="true" />
            <div>
              <p className="font-semibold">Complete your student onboarding</p>
              <p className="text-xs text-emerald-800">
                Add your college, skills you teach & learn, learning goals, and weekly availability.
              </p>
            </div>
          </div>
          <Button size="sm" asChild>
            <Link to="/onboarding">Finish Onboarding</Link>
          </Button>
        </Alert>
      )}

      {!user.email_verified && (
        <Alert className="border-amber-200 bg-amber-50 text-amber-950 justify-between flex-col sm:flex-row sm:items-center">
          <div className="flex items-start gap-3">
            <MailWarning className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
            <div>
              <p className="font-semibold">Verify your email address</p>
              <p className="text-xs text-amber-800">
                Your email ({user.email}) is not verified yet. Confirm it to unlock full campus
                trust features.
              </p>
            </div>
          </div>
          <Button
            size="sm"
            variant="outline"
            disabled={resendMutation.isPending}
            onClick={() => resendMutation.mutate()}
          >
            {resendMutation.isPending ? "Sending..." : "Resend Verification Link"}
          </Button>
        </Alert>
      )}

      {resendMutation.data && (
        <Alert variant="success">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{resendMutation.data.message}</span>
        </Alert>
      )}

      <div className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">Account Verification</CardTitle>
              <UserCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            </div>
            <CardDescription>Live verification status from PostgreSQL</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-slate-600">Email</span>
              <Badge variant={user.email_verified ? "default" : "muted"}>
                {user.email_verified ? "Verified" : "Pending"}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-600">Google Sign-In</span>
              <Badge variant={user.google_linked ? "default" : "outline"}>
                {user.google_linked ? "Linked" : "Not linked"}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-600">Profile Visibility</span>
              <Badge variant="outline" className="capitalize">
                {user.profile_visibility.replace("_", " ")}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-600">Learning Credits</span>
              <Badge variant="default">{user.credit_balance ?? 10} credits</Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">Academic Identity & Skills</CardTitle>
              <GraduationCap className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            </div>
            <CardDescription>Campus, degree, and declared skills</CardDescription>
          </CardHeader>
          <CardContent className="space-y-1.5 text-sm">
            <p>
              <span className="text-slate-500">College:</span>{" "}
              <span className="font-medium text-navy-900">
                {user.college_name || "Not specified yet"}
              </span>
            </p>
            <p>
              <span className="text-slate-500">Program:</span>{" "}
              <span className="font-medium text-navy-900">
                {[user.degree, user.branch].filter(Boolean).join(" · ") || "Not specified yet"}
              </span>
            </p>
            <p>
              <span className="text-slate-500">Skills:</span>{" "}
              <span className="font-medium text-navy-900">
                {user.skills_offered.length} teaching · {user.skills_wanted.length} learning
              </span>
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">Preferences & Security</CardTitle>
              <Shield className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            </div>
            <CardDescription>Availability and active devices</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <p className="text-slate-600">
              Availability: <strong>{user.weekly_availability_hours} hrs/week</strong> (
              {user.preferred_language})
            </p>
            <div className="flex flex-col gap-2">
              <Button size="sm" variant="outline" asChild className="w-full">
                <Link to="/colleges">Browse Colleges Directory</Link>
              </Button>
              <Button size="sm" variant="outline" asChild className="w-full">
                <Link to="/sessions">Manage Sessions & Security</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Live Daily Engagement Hub (100% Backend-Derived) */}
      {dailyQuery.data && (
        <div className="space-y-6 pt-2">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="border-emerald-200 bg-emerald-50/40">
              <CardHeader className="pb-2">
                <CardDescription>Credit Balance</CardDescription>
                <CardTitle className="flex items-center gap-2 text-2xl font-extrabold text-navy-900">
                  <Coins className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                  {dailyQuery.data.credit_balance} credits
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-600">
                {dailyQuery.data.held_balance} held in active sessions
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Sessions</CardDescription>
                <CardTitle className="flex items-center gap-2 text-2xl font-bold text-navy-900">
                  <Calendar className="h-5 w-5 text-navy-700" aria-hidden="true" />
                  {dailyQuery.data.pending_sessions.length}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-600">
                <Link to="/learning-sessions" className="font-semibold text-emerald-700 underline">
                  Manage scheduled sessions
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>New Messages & Alerts</CardDescription>
                <CardTitle className="flex items-center gap-2 text-2xl font-bold text-navy-900">
                  <MessageSquare className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                  {dailyQuery.data.unread_messages_count} msg ·{" "}
                  {dailyQuery.data.unread_notifications_count} alerts
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-600 flex gap-3">
                <Link to="/messages" className="font-semibold text-emerald-700 underline">
                  Messages
                </Link>
                <Link to="/notifications" className="font-semibold text-emerald-700 underline">
                  Notification Centre
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Available Challenges</CardDescription>
                <CardTitle className="flex items-center gap-2 text-2xl font-bold text-navy-900">
                  <Award className="h-5 w-5 text-amber-500" aria-hidden="true" />
                  {dailyQuery.data.available_challenges.length}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-600">
                <Link to="/challenges" className="font-semibold text-emerald-700 underline">
                  Explore optional challenges
                </Link>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="flex items-center gap-2 text-base">
                  <HelpCircle className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  Relevant Learning Requests & Quick Help
                </CardTitle>
                <CardDescription>
                  Open peer questions matching your skills and incoming session requests.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5 text-sm">
                {dailyQuery.data.relevant_quick_help.length === 0 &&
                dailyQuery.data.incoming_learning_requests.length === 0 ? (
                  <p className="text-slate-500 text-xs">
                    No open peer requests right now. Check back anytime!
                  </p>
                ) : (
                  <>
                    {dailyQuery.data.incoming_learning_requests.map((lr) => (
                      <div key={lr.id} className="rounded-lg border border-emerald-200 bg-emerald-50/40 p-2.5 text-xs">
                        <p className="font-semibold text-navy-900">{lr.title}</p>
                        <p className="text-slate-600">
                          From {lr.requester?.full_name ?? "Peer"} · {lr.skill.name}
                        </p>
                      </div>
                    ))}
                    {dailyQuery.data.relevant_quick_help.map((qh) => (
                      <div key={qh.id} className="rounded-lg border border-slate-200 p-2.5 text-xs">
                        <p className="font-semibold text-navy-900">{qh.title}</p>
                        <p className="text-slate-600">
                          {qh.skill.name} · {qh.difficulty_level}
                        </p>
                      </div>
                    ))}
                  </>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Users className="h-4 w-4 text-navy-700" aria-hidden="true" />
                  Suggested Peers & Available Challenges
                </CardTitle>
                <CardDescription>
                  Explainable peer matches and active skill challenges.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                {dailyQuery.data.suggested_students.slice(0, 3).map((peer) => (
                  <div
                    key={peer.id}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2"
                  >
                    <div>
                      <p className="font-semibold text-navy-900">{peer.full_name}</p>
                      <p className="text-slate-500">
                        {peer.college_name || "Campus Peer"} ·{" "}
                        {peer.match_reasons[0] || "Compatible skills"}
                      </p>
                    </div>
                    <Button size="sm" variant="outline" asChild>
                      <Link to={`/u/${peer.username}`}>View</Link>
                    </Button>
                  </div>
                ))}
                {dailyQuery.data.available_challenges.slice(0, 3).map((ch) => (
                  <div
                    key={ch.id}
                    className="flex items-center justify-between rounded-lg border border-amber-200 bg-amber-50/40 px-3 py-2"
                  >
                    <div>
                      <p className="font-semibold text-navy-900">{ch.title}</p>
                      <p className="text-slate-600 capitalize">
                        {ch.category.replace("_", " ")} · +{ch.credit_reward} credits
                      </p>
                    </div>
                    <Button size="sm" variant="navy" asChild>
                      <Link to="/challenges">Open</Link>
                    </Button>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <Bell className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                Recent Verified Activity
              </CardTitle>
              <CardDescription>
                Actual ledger events, scheduled sessions, and submitted challenges.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {dailyQuery.data.recent_activity.length === 0 ? (
                <p className="text-xs text-slate-500">No recent activity recorded yet.</p>
              ) : (
                <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                  {dailyQuery.data.recent_activity.slice(0, 6).map((act) => (
                    <div key={act.id} className="flex items-center justify-between px-3.5 py-2 text-xs">
                      <div>
                        <p className="font-semibold text-navy-900">{act.title}</p>
                        {act.detail && <p className="text-slate-500">{act.detail}</p>}
                      </div>
                      <span className="text-slate-400">
                        {new Date(act.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
