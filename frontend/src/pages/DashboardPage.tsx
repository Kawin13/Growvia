import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Bell,
  Calendar,
  CheckCircle2,
  Coins,
  Compass,
  Inbox,
  MailWarning,
  MessageSquare,
  Sparkles,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";

import { LoadingSkeleton } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth/auth-context";
import { apiClient } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";
import type { DailyDashboardResponse, NotificationListResponse } from "@/types/api";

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

  const notificationsQuery = useQuery({
    queryKey: ["notifications", "dashboard-recent"],
    enabled: Boolean(user),
    queryFn: async () => {
      const res = await apiClient.get<NotificationListResponse>("/notifications?page_size=4");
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

  const completionChecks = [
    Boolean(user.email_verified),
    Boolean(user.college_name),
    Boolean(user.bio),
    user.skills_offered.length > 0,
    user.skills_wanted.length > 0,
    Boolean(user.learning_goals),
  ];
  const completionPct = Math.round(
    (completionChecks.filter(Boolean).length / completionChecks.length) * 100
  );

  const daily = dailyQuery.data;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <PageHeader
        title={`Welcome, ${user.full_name}`}
        description={`@${user.username} · ${user.college_name ?? "Complete your college profile"} · ${user.skills_offered.length} teaching · ${user.skills_wanted.length} learning`}
        actions={
          <Button asChild>
            <Link to="/discover">
              <Compass className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Find Peers
            </Link>
          </Button>
        }
      />

      {!user.email_verified && (
        <Alert className="flex flex-col gap-3 border-amber-200 bg-amber-50 text-amber-950 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5">
            <MailWarning className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div>
              <p className="font-semibold">Verify your email address</p>
              <p className="text-xs opacity-90">
                Verify <strong>{user.email}</strong> to unlock full session scheduling and trust badges.
              </p>
            </div>
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={() => resendMutation.mutate()}
            disabled={resendMutation.isPending}
          >
            {resendMutation.isPending ? "Sending..." : "Resend verification"}
          </Button>
        </Alert>
      )}

      {resendMutation.isSuccess && (
        <Alert variant="success">{resendMutation.data.message}</Alert>
      )}

      {/* Next Recommended Action for New / Active Students */}
      {(daily?.pending_sessions.length ?? 0) === 0 && (
        <div className="flex flex-col gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/60 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <p className="text-sm font-bold text-navy-900">
              What you can do next: Find Your First Learning Partner
            </p>
            <p className="text-xs text-slate-700">
              Browse students across Indian colleges who teach what you want to learn, or share your own skills to earn Growvia credits.
            </p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {user.skills_offered.slice(0, 3).map((s) => (
                <Badge key={s.id} variant="default" className="text-[11px]">
                  Can teach: {s.skill.name}
                </Badge>
              ))}
              {user.skills_wanted.slice(0, 3).map((s) => (
                <Badge key={s.id} variant="outline" className="text-[11px]">
                  Learning: {s.skill.name}
                </Badge>
              ))}
            </div>
          </div>
          <div className="flex flex-wrap gap-2 shrink-0">
            <Button asChild>
              <Link to="/discover">Find Your First Learning Partner</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/quick-help">Ask a Quick Question</Link>
            </Button>
          </div>
        </div>
      )}

      {/* Focused Overview Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Profile Completion</CardDescription>
            <CardTitle className="text-2xl text-navy-900">{completionPct}%</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-emerald-600 transition-all"
                style={{ width: `${completionPct}%` }}
              />
            </div>
            <Link to="/profile/edit" className="text-xs font-semibold text-emerald-700 hover:underline">
              {completionPct < 100 ? "Complete profile →" : "Profile ready →"}
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <Coins className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Wallet Balance
            </CardDescription>
            <CardTitle className="text-2xl text-navy-900">
              {daily?.credit_balance ?? user.credit_balance ?? 0} credits
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-slate-500">
              {daily?.held_balance ?? 0} held in active sessions ·{" "}
              <Link to="/wallet" className="font-semibold text-emerald-700 hover:underline">
                Wallet
              </Link>
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <Calendar className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Upcoming Sessions
            </CardDescription>
            <CardTitle className="text-2xl text-navy-900">
              {daily?.pending_sessions.length ?? 0}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Link to="/learning-sessions" className="text-xs font-semibold text-emerald-700 hover:underline">
              Manage sessions →
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5">
              <MessageSquare className="h-4 w-4 text-navy-700" aria-hidden="true" />
              Unread Activity
            </CardDescription>
            <CardTitle className="text-2xl text-navy-900">
              {(daily?.unread_messages_count ?? 0) + (daily?.unread_notifications_count ?? 0)}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-500">
            {daily?.unread_messages_count ?? 0} messages · {daily?.unread_notifications_count ?? 0}{" "}
            notifications
          </CardContent>
        </Card>
      </div>

      {dailyQuery.isLoading ? (
        <LoadingSkeleton rows={3} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Suggested Students */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle className="flex items-center gap-2 text-base text-navy-900">
                  <Users className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  Suggested Students & Skill Matches
                </CardTitle>
                <CardDescription>Peers matched to your teaching and learning skills.</CardDescription>
              </div>
              <Link to="/discover" className="text-xs font-semibold text-emerald-700 hover:underline">
                Explore all
              </Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {(daily?.suggested_students ?? []).length === 0 ? (
                <p className="text-xs text-slate-500">
                  Add skills you want to learn in{" "}
                  <Link to="/profile/edit" className="text-emerald-700 underline">
                    Edit Profile
                  </Link>{" "}
                  to get personalized peer recommendations.
                </p>
              ) : (
                (daily?.suggested_students ?? []).slice(0, 3).map((peer) => (
                  <div
                    key={peer.id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-3"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-navy-900 truncate">
                        {peer.full_name}{" "}
                        <span className="font-normal text-slate-500">@{peer.username}</span>
                      </p>
                      <p className="text-xs text-slate-500 truncate">
                        {peer.college_name ?? "Verified Student"}
                      </p>
                    </div>
                    <Button size="sm" variant="outline" asChild>
                      <Link to={`/u/${peer.username}`}>View</Link>
                    </Button>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {/* Incoming Learning Requests */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle className="flex items-center gap-2 text-base text-navy-900">
                  <Inbox className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  Incoming Learning Requests
                </CardTitle>
                <CardDescription>Students requesting your mentoring.</CardDescription>
              </div>
              <Link to="/requests" className="text-xs font-semibold text-emerald-700 hover:underline">
                View requests
              </Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {(daily?.incoming_learning_requests ?? []).length === 0 ? (
                <p className="text-xs text-slate-500">No pending incoming learning requests.</p>
              ) : (
                (daily?.incoming_learning_requests ?? []).slice(0, 3).map((req) => (
                  <div
                    key={req.id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-3"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-navy-900 truncate">{req.title}</p>
                      <p className="text-xs text-slate-500">
                        {req.requester?.full_name ?? "Peer"} · {req.skill.name}
                      </p>
                    </div>
                    <StatusBadge status={req.status} />
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {/* Upcoming Sessions & Recent Messages */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle className="flex items-center gap-2 text-base text-navy-900">
                  <Calendar className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  Upcoming Sessions
                </CardTitle>
                <CardDescription>Scheduled 1:1 sessions needing attention.</CardDescription>
              </div>
              <Link
                to="/learning-sessions"
                className="text-xs font-semibold text-emerald-700 hover:underline"
              >
                All sessions
              </Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {(daily?.pending_sessions ?? []).length === 0 ? (
                <p className="text-xs text-slate-500">No upcoming sessions scheduled yet.</p>
              ) : (
                (daily?.pending_sessions ?? []).slice(0, 3).map((s) => (
                  <div
                    key={s.id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-3"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-navy-900 truncate">
                        {s.title ?? s.skill?.name ?? "Peer Session"}
                      </p>
                      <p className="text-xs text-slate-500">
                        {s.scheduled_start ? new Date(s.scheduled_start).toLocaleString() : "TBD"}
                      </p>
                    </div>
                    <StatusBadge status={s.status} />
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {/* Recent Messages & Notifications */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle className="flex items-center gap-2 text-base text-navy-900">
                  <Bell className="h-4 w-4 text-navy-700" aria-hidden="true" />
                  Recent Messages & Notifications
                </CardTitle>
                <CardDescription>Latest conversations and platform alerts.</CardDescription>
              </div>
              <Link to="/messages" className="text-xs font-semibold text-emerald-700 hover:underline">
                Open chat
              </Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {(daily?.recent_conversations ?? []).slice(0, 2).map((conv) => (
                <Link
                  key={conv.id}
                  to={`/messages?conversation=${conv.id}`}
                  className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 hover:bg-slate-50"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-navy-900 truncate">
                      {conv.peer?.full_name ?? "Peer conversation"}
                    </p>
                    <p className="text-xs text-slate-500 truncate">
                      {conv.last_message_preview ?? "Open chat"}
                    </p>
                  </div>
                  <Badge variant="outline">Chat</Badge>
                </Link>
              ))}
              {(notificationsQuery.data?.items ?? []).slice(0, 2).map((n) => (
                <div
                  key={n.id}
                  className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs"
                >
                  <span className="truncate font-medium text-slate-700">{n.title}</span>
                  <span className="text-slate-400 shrink-0 ml-2">
                    {new Date(n.created_at).toLocaleDateString()}
                  </span>
                </div>
              ))}
              {(daily?.recent_conversations ?? []).length === 0 &&
                (notificationsQuery.data?.items ?? []).length === 0 && (
                  <p className="text-xs text-slate-500">No recent messages or notifications.</p>
                )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Daily Learning Activity */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base text-navy-900">
            <Sparkles className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            Daily Learning Activity
          </CardTitle>
          <CardDescription>Recent verified milestones, sessions, and skill practice.</CardDescription>
        </CardHeader>
        <CardContent>
          {(daily?.recent_activity ?? []).length === 0 ? (
            <p className="text-xs text-slate-500">
              Complete a session or skill challenge to record your first daily learning milestone.
            </p>
          ) : (
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {(daily?.recent_activity ?? []).slice(0, 6).map((act) => (
                <div
                  key={act.id}
                  className="flex items-center gap-2 rounded-lg border border-slate-200 p-3 text-xs"
                >
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="font-semibold text-navy-900 truncate">{act.title}</p>
                    <p className="text-slate-500">{new Date(act.created_at).toLocaleDateString()}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
