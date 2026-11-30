import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bell,
  Calendar,
  Check,
  CheckCheck,
  Clock,
  History,
  Send,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  AuditLogPublic,
  LearningRequestPublic,
  NotificationListResponse,
  PaginatedResponse,
} from "@/types/api";

export function RequestsPage() {
  const { user, refreshSession } = useAuth();
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<"incoming" | "outgoing" | "notifications">("incoming");
  const [scheduleId, setScheduleId] = useState<string | null>(null);
  const [scheduleStart, setScheduleStart] = useState("");
  const [meetingLink, setMeetingLink] = useState("");
  const [durationMins, setDurationMins] = useState("60");

  const [disputeId, setDisputeId] = useState<string | null>(null);
  const [disputeReason, setDisputeReason] = useState("");

  const [auditId, setAuditId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const requestsQuery = useQuery({
    queryKey: ["learning-requests", activeTab],
    enabled: activeTab !== "notifications",
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<LearningRequestPublic>>(
        "/learning-requests",
        {
          params: { box: activeTab === "incoming" ? "incoming" : "outgoing" },
        }
      );
      return res.data;
    },
  });

  const notificationsQuery = useQuery({
    queryKey: ["notifications"],
    queryFn: async () => {
      const res = await apiClient.get<NotificationListResponse>("/notifications");
      return res.data;
    },
  });

  const auditQuery = useQuery({
    queryKey: ["learning-requests", "audit", auditId],
    enabled: Boolean(auditId),
    queryFn: async () => {
      const res = await apiClient.get<AuditLogPublic[]>(`/learning-requests/${auditId}/audit`);
      return res.data;
    },
  });

  const refreshAll = async () => {
    await queryClient.invalidateQueries({ queryKey: ["learning-requests"] });
    await queryClient.invalidateQueries({ queryKey: ["notifications"] });
    await refreshSession();
  };

  const transitionMutation = useMutation({
    mutationFn: async ({
      id,
      endpoint,
      body,
    }: {
      id: string;
      endpoint: "accept" | "reject" | "confirm-completion" | "cancel";
      body?: Record<string, unknown>;
    }) => {
      await apiClient.post(`/learning-requests/${id}/${endpoint}`, body ?? {});
    },
    onSuccess: async (_data, vars) => {
      setErrorMsg(null);
      setSuccessMsg(`Learning request updated (${vars.endpoint.replace("-", " ")}).`);
      await refreshAll();
    },
    onError: (err) => {
      setSuccessMsg(null);
      setErrorMsg(err instanceof ApiClientError ? err.message : "Transition failed.");
    },
  });

  const scheduleMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/learning-requests/${id}/schedule`, {
        scheduled_start: new Date(scheduleStart).toISOString(),
        session_duration_minutes: Number(durationMins) || 60,
        meeting_link: meetingLink.trim() || null,
      });
    },
    onSuccess: async () => {
      setScheduleId(null);
      setScheduleStart("");
      setMeetingLink("");
      setErrorMsg(null);
      setSuccessMsg("Session scheduled and participant notified.");
      await refreshAll();
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not schedule session.");
    },
  });

  const disputeMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/learning-requests/${id}/dispute`, {
        reason: disputeReason.trim(),
      });
    },
    onSuccess: async () => {
      setDisputeId(null);
      setDisputeReason("");
      setErrorMsg(null);
      setSuccessMsg("Dispute logged for review.");
      await refreshAll();
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not submit dispute.");
    },
  });

  const readNotifMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/notifications/${id}/read`);
    },
    onSuccess: refreshAll,
  });

  const readAllNotifsMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/notifications/read-all");
    },
    onSuccess: refreshAll,
  });

  const unreadCount = notificationsQuery.data?.unread_count ?? 0;

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Learning Requests & Notifications
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Manage 1-on-1 session lifecycles (PENDING → ACCEPTED → SCHEDULED → COMPLETED) and stay
            notified. Available credits: <strong>{user?.credit_balance ?? 10}</strong>
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5 rounded-xl border border-slate-200 bg-white p-1.5">
          <Button
            type="button"
            size="sm"
            variant={activeTab === "incoming" ? "navy" : "ghost"}
            onClick={() => setActiveTab("incoming")}
          >
            Incoming Requests
          </Button>
          <Button
            type="button"
            size="sm"
            variant={activeTab === "outgoing" ? "navy" : "ghost"}
            onClick={() => setActiveTab("outgoing")}
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            Outgoing Requests
          </Button>
          <Button
            type="button"
            size="sm"
            variant={activeTab === "notifications" ? "navy" : "ghost"}
            onClick={() => setActiveTab("notifications")}
          >
            <Bell className="h-3.5 w-3.5" aria-hidden="true" />
            Notifications {unreadCount > 0 ? `(${unreadCount})` : ""}
          </Button>
        </div>
      </div>

      {errorMsg && <Alert variant="destructive">{errorMsg}</Alert>}
      {successMsg && <Alert variant="success">{successMsg}</Alert>}

      {activeTab === "notifications" ? (
        <Card>
          <CardContent className="p-5 space-y-4">
            <div className="flex items-center justify-between">
              <p className="font-semibold text-navy-900">
                Activity Notifications ({unreadCount} unread)
              </p>
              {unreadCount > 0 && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => readAllNotifsMutation.mutate()}
                >
                  <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Mark all read
                </Button>
              )}
            </div>

            {!notificationsQuery.data || notificationsQuery.data.items.length === 0 ? (
              <p className="text-sm text-slate-500 py-8 text-center">No notifications yet.</p>
            ) : (
              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {notificationsQuery.data.items.map((notif) => (
                  <div
                    key={notif.id}
                    className={`flex items-start justify-between gap-4 p-4 ${
                      notif.is_read ? "bg-white" : "bg-emerald-50/50"
                    }`}
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <p className="text-sm font-semibold text-navy-900">{notif.title}</p>
                        {!notif.is_read && <Badge>New</Badge>}
                      </div>
                      <p className="text-sm text-slate-700">{notif.body}</p>
                      <p className="text-xs text-slate-400">
                        {new Date(notif.created_at).toLocaleString()}
                      </p>
                    </div>
                    {!notif.is_read && (
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => readNotifMutation.mutate(notif.id)}
                      >
                        Mark read
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {requestsQuery.isLoading ? (
            <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white" />
          ) : !requestsQuery.data || requestsQuery.data.items.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center space-y-3">
                <p className="text-sm text-slate-600">
                  No {activeTab} learning requests found.
                </p>
                <Button variant="outline" asChild>
                  <Link to="/discover">Find Peers to Learn With</Link>
                </Button>
              </CardContent>
            </Card>
          ) : (
            requestsQuery.data.items.map((req) => {
              const isMentor = user?.id === req.mentor_id;
              const isLearner = user?.id === req.requester_id;
              const userConfirmed = isLearner
                ? req.learner_confirmed_completion
                : req.mentor_confirmed_completion;

              return (
                <Card key={req.id}>
                  <CardContent className="p-5 space-y-4">
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge>{req.skill.name}</Badge>
                          <Badge variant="outline" className="uppercase">
                            {req.status}
                          </Badge>
                          <Badge variant="muted">{req.credit_cost} credits</Badge>
                        </div>
                        <h2 className="font-display text-lg font-bold text-navy-900">{req.title}</h2>
                        <p className="text-xs text-slate-500">
                          Learner: {req.requester?.full_name ?? "Student"} · Mentor:{" "}
                          {req.mentor?.full_name ?? "Peer"}
                        </p>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        {isMentor && req.status === "pending" && (
                          <>
                            <Button
                              type="button"
                              size="sm"
                              variant="navy"
                              onClick={() =>
                                transitionMutation.mutate({ id: req.id, endpoint: "accept" })
                              }
                            >
                              <Check className="h-3.5 w-3.5" aria-hidden="true" />
                              Accept
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                transitionMutation.mutate({ id: req.id, endpoint: "reject" })
                              }
                            >
                              <X className="h-3.5 w-3.5" aria-hidden="true" />
                              Reject
                            </Button>
                          </>
                        )}

                        {req.status === "accepted" && (
                          <Button
                            type="button"
                            size="sm"
                            variant="navy"
                            onClick={() =>
                              setScheduleId((cur) => (cur === req.id ? null : req.id))
                            }
                          >
                            <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                            Schedule Session
                          </Button>
                        )}

                        {req.status === "scheduled" && !userConfirmed && (
                          <Button
                            type="button"
                            size="sm"
                            variant="default"
                            onClick={() =>
                              transitionMutation.mutate({
                                id: req.id,
                                endpoint: "confirm-completion",
                              })
                            }
                          >
                            <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
                            Confirm Completed
                          </Button>
                        )}

                        {req.status === "scheduled" && userConfirmed && (
                          <Badge variant="outline">Awaiting partner confirmation</Badge>
                        )}

                        {(req.status === "pending" ||
                          req.status === "accepted" ||
                          req.status === "scheduled") && (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              transitionMutation.mutate({ id: req.id, endpoint: "cancel" })
                            }
                          >
                            Cancel
                          </Button>
                        )}

                        {(req.status === "accepted" ||
                          req.status === "scheduled" ||
                          req.status === "completed") && (
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              setDisputeId((cur) => (cur === req.id ? null : req.id))
                            }
                          >
                            <AlertTriangle className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                            Dispute
                          </Button>
                        )}

                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() => setAuditId((cur) => (cur === req.id ? null : req.id))}
                        >
                          <History className="h-3.5 w-3.5" aria-hidden="true" />
                          Audit
                        </Button>
                      </div>
                    </div>

                    <p className="text-sm text-slate-700">{req.description}</p>

                    {req.scheduled_start && (
                      <div className="flex flex-wrap items-center gap-4 rounded-lg bg-emerald-50/70 px-3 py-2 text-xs text-emerald-950">
                        <span className="inline-flex items-center gap-1.5 font-medium">
                          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                          Scheduled: {new Date(req.scheduled_start).toLocaleString()} (
                          {req.session_duration_minutes} min)
                        </span>
                        {req.meeting_link && (
                          <a
                            href={req.meeting_link}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="font-semibold underline"
                          >
                            Join Meeting Link
                          </a>
                        )}
                      </div>
                    )}

                    {scheduleId === req.id && (
                      <div className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-3">
                        <div className="space-y-1">
                          <Label htmlFor={`sched-start-${req.id}`}>Start Time</Label>
                          <Input
                            id={`sched-start-${req.id}`}
                            type="datetime-local"
                            value={scheduleStart}
                            onChange={(e) => setScheduleStart(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor={`sched-dur-${req.id}`}>Duration (mins)</Label>
                          <Input
                            id={`sched-dur-${req.id}`}
                            type="number"
                            min={15}
                            max={240}
                            value={durationMins}
                            onChange={(e) => setDurationMins(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor={`sched-link-${req.id}`}>Meeting URL</Label>
                          <Input
                            id={`sched-link-${req.id}`}
                            value={meetingLink}
                            onChange={(e) => setMeetingLink(e.target.value)}
                            placeholder="https://meet.google.com/..."
                          />
                        </div>
                        <div className="sm:col-span-3 flex justify-end gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => setScheduleId(null)}
                          >
                            Cancel
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="navy"
                            disabled={!scheduleStart || scheduleMutation.isPending}
                            onClick={() => scheduleMutation.mutate(req.id)}
                          >
                            Confirm Schedule
                          </Button>
                        </div>
                      </div>
                    )}

                    {disputeId === req.id && (
                      <div className="flex gap-2">
                        <Input
                          value={disputeReason}
                          onChange={(e) => setDisputeReason(e.target.value)}
                          placeholder="Describe issue with this session..."
                        />
                        <Button
                          type="button"
                          size="sm"
                          variant="navy"
                          disabled={disputeReason.trim().length < 5}
                          onClick={() => disputeMutation.mutate(req.id)}
                        >
                          Submit Dispute
                        </Button>
                      </div>
                    )}

                    {auditId === req.id && auditQuery.data && (
                      <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                        <p className="font-bold text-slate-700">Audit History</p>
                        {auditQuery.data.map((entry) => (
                          <p key={entry.id} className="text-slate-600">
                            • <span className="font-semibold">{entry.action}</span>{" "}
                            {entry.from_status || "start"} → {entry.to_status || "end"} (
                            {new Date(entry.created_at).toLocaleString()})
                          </p>
                        ))}
                      </div>
                    )}
                  </CardContent>
                </Card>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
