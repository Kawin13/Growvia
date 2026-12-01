import { useQuery } from "@tanstack/react-query";
import { BookOpen, Calendar, GraduationCap, Inbox, Send } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";

import { LEARNING_SUBNAV } from "@/app/layouts/navigation-config";
import { EmptyState, LoadingSkeleton } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { SectionSubnav } from "@/components/common/TabBar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth/auth-context";
import { apiClient } from "@/lib/api-client";
import type {
  LearningRequestPublic,
  LearningSessionPublic,
  PaginatedResponse,
} from "@/types/api";

export function MyLearningPage() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const activeFocus = searchParams.get("tab");

  const incomingQuery = useQuery({
    queryKey: ["learning-requests", "overview-incoming"],
    enabled: Boolean(user),
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<LearningRequestPublic>>(
        "/learning-requests",
        { params: { box: "incoming", page_size: 10 } }
      );
      return res.data;
    },
  });

  const outgoingQuery = useQuery({
    queryKey: ["learning-requests", "overview-outgoing"],
    enabled: Boolean(user),
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<LearningRequestPublic>>(
        "/learning-requests",
        { params: { box: "outgoing", page_size: 10 } }
      );
      return res.data;
    },
  });

  const sessionsQuery = useQuery({
    queryKey: ["learning-sessions", "overview"],
    enabled: Boolean(user),
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<LearningSessionPublic>>(
        "/learning-sessions",
        { params: { page_size: 20 } }
      );
      return res.data;
    },
  });

  const teachingSessions = (sessionsQuery.data?.items ?? []).filter(
    (s) => s.mentor_id === user?.id
  );
  const learningSessions = (sessionsQuery.data?.items ?? []).filter(
    (s) => s.learner_id === user?.id
  );

  const isLoading =
    incomingQuery.isLoading || outgoingQuery.isLoading || sessionsQuery.isLoading;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <PageHeader
        title="My Learning & Teaching"
        description="Track your peer mentoring sessions separately from skills you are actively learning."
        breadcrumbs={[{ label: "My Learning" }]}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" asChild>
              <Link to="/requests">Manage Requests</Link>
            </Button>
            <Button asChild>
              <Link to="/learning-sessions">Schedule Session</Link>
            </Button>
          </div>
        }
      />

      <SectionSubnav items={LEARNING_SUBNAV} ariaLabel="My Learning sections" />

      {isLoading ? (
        <LoadingSkeleton rows={3} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* My Teaching Column */}
          {activeFocus !== "learning" && (
          <Card className={activeFocus === "teaching" ? "border-emerald-400 lg:col-span-2" : "border-emerald-200/80"}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-lg text-navy-900">
                  <GraduationCap className="h-5 w-5 text-emerald-700" aria-hidden="true" />
                  My Teaching (Mentor)
                </CardTitle>
                <Badge variant="default">
                  {teachingSessions.length} sessions · {incomingQuery.data?.total ?? 0} requests
                </Badge>
              </div>
              <CardDescription>
                Incoming learning requests from peers and sessions where you are the mentor.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <span className="flex items-center gap-1">
                    <Inbox className="h-3.5 w-3.5" aria-hidden="true" />
                    Incoming Requests
                  </span>
                  <Link to="/requests" className="text-emerald-700 hover:underline">
                    View all
                  </Link>
                </div>
                {(incomingQuery.data?.items ?? []).length === 0 ? (
                  <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-500">
                    No incoming mentoring requests yet.
                  </p>
                ) : (
                  (incomingQuery.data?.items ?? []).slice(0, 3).map((req) => (
                    <div
                      key={req.id}
                      className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-3"
                    >
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-navy-900 truncate">{req.title}</p>
                        <p className="text-xs text-slate-500">
                          From {req.requester?.full_name ?? "Peer"} · {req.skill.name}
                        </p>
                      </div>
                      <StatusBadge status={req.status} />
                    </div>
                  ))
                )}
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <span className="flex items-center gap-1">
                    <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                    Teaching Sessions
                  </span>
                  <Link to="/learning-sessions" className="text-emerald-700 hover:underline">
                    Open sessions
                  </Link>
                </div>
                {teachingSessions.length === 0 ? (
                  <EmptyState
                    icon={GraduationCap}
                    title="No teaching sessions yet"
                    description="Accept an incoming request or schedule a mentoring session."
                  />
                ) : (
                  teachingSessions.slice(0, 3).map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-3"
                    >
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-navy-900 truncate">
                          {s.title ?? s.skill?.name ?? "Mentoring Session"}
                        </p>
                        <p className="text-xs text-slate-500">
                          Learner: {s.learner?.full_name ?? "Peer"} ·{" "}
                          {s.scheduled_start ? new Date(s.scheduled_start).toLocaleDateString() : "TBD"}
                        </p>
                      </div>
                      <StatusBadge status={s.status} />
                    </div>
                  ))
                )}
              </div>
            </CardContent>
          </Card>
          )}

          {/* My Learning Column */}
          {activeFocus !== "teaching" && (
          <Card className={activeFocus === "learning" ? "border-navy-400 lg:col-span-2" : "border-navy-200/80"}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-lg text-navy-900">
                  <BookOpen className="h-5 w-5 text-navy-700" aria-hidden="true" />
                  My Learning (Learner)
                </CardTitle>
                <Badge variant="outline">
                  {learningSessions.length} sessions · {outgoingQuery.data?.total ?? 0} sent
                </Badge>
              </div>
              <CardDescription>
                Requests you sent to mentors and sessions where you are learning a skill.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <span className="flex items-center gap-1">
                    <Send className="h-3.5 w-3.5" aria-hidden="true" />
                    Sent Requests
                  </span>
                  <Link to="/requests" className="text-emerald-700 hover:underline">
                    View all
                  </Link>
                </div>
                {(outgoingQuery.data?.items ?? []).length === 0 ? (
                  <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-500">
                    No sent learning requests yet.
                  </p>
                ) : (
                  (outgoingQuery.data?.items ?? []).slice(0, 3).map((req) => (
                    <div
                      key={req.id}
                      className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-3"
                    >
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-navy-900 truncate">{req.title}</p>
                        <p className="text-xs text-slate-500">
                          Mentor: {req.mentor?.full_name ?? "Peer"} · {req.skill.name}
                        </p>
                      </div>
                      <StatusBadge status={req.status} />
                    </div>
                  ))
                )}
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <span className="flex items-center gap-1">
                    <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                    Learning Sessions
                  </span>
                  <Link to="/learning-sessions" className="text-emerald-700 hover:underline">
                    Open sessions
                  </Link>
                </div>
                {learningSessions.length === 0 ? (
                  <EmptyState
                    icon={BookOpen}
                    title="No learning sessions yet"
                    description="Discover peers to request a 1:1 learning session."
                    action={
                      <Button size="sm" asChild>
                        <Link to="/discover">Find Mentors</Link>
                      </Button>
                    }
                  />
                ) : (
                  learningSessions.slice(0, 3).map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-3"
                    >
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-navy-900 truncate">
                          {s.title ?? s.skill?.name ?? "Learning Session"}
                        </p>
                        <p className="text-xs text-slate-500">
                          Mentor: {s.mentor?.full_name ?? "Peer"} ·{" "}
                          {s.scheduled_start ? new Date(s.scheduled_start).toLocaleDateString() : "TBD"}
                        </p>
                      </div>
                      <StatusBadge status={s.status} />
                    </div>
                  ))
                )}
              </div>
            </CardContent>
          </Card>
          )}
        </div>
      )}
    </div>
  );
}
