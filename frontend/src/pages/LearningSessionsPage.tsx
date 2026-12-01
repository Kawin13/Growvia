import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Calendar,
  CalendarCheck2,
  Check,
  Clock,
  Globe,
  MapPin,
  MessageSquare,
  Plus,
  Star,
  Video,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";

import { LEARNING_SUBNAV } from "@/app/layouts/navigation-config";
import { SectionSubnav } from "@/components/common/TabBar";
import { FeatureExplainer } from "@/components/common/UxHelpers";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  DiscoverStudentCard,
  LearningSessionPublic,
  PaginatedResponse,
  SessionFormat,
  SkillPublic,
} from "@/types/api";

function defaultSessionLocalTime(): string {
  const dt = new Date(Date.now() + 24 * 60 * 60 * 1000);
  const offset = dt.getTimezoneOffset() * 60000;
  return new Date(dt.getTime() - offset).toISOString().slice(0, 16);
}

export function LearningSessionsPage() {
  const { user, refreshSession } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();

  const initialMentorId = searchParams.get("mentor") ?? "";
  const [showScheduleForm, setShowScheduleForm] = useState(Boolean(initialMentorId));
  const [mentorId, setMentorId] = useState(initialMentorId);
  const [skillId, setSkillId] = useState("");
  const [title, setTitle] = useState("");
  const [agenda, setAgenda] = useState("");
  const [startLocal, setStartLocal] = useState<string>(defaultSessionLocalTime);
  const [durationMinutes, setDurationMinutes] = useState("60");
  const [sessionFormat, setSessionFormat] = useState<SessionFormat>("online");
  const [meetingLink, setMeetingLink] = useState("");
  const [location, setLocation] = useState("");
  const [creditCost, setCreditCost] = useState("1");

  const [statusFilter, setStatusFilter] = useState("all");
  const [reschedId, setReschedId] = useState<string | null>(null);
  const [reschedStart, setReschedStart] = useState<string>(defaultSessionLocalTime);
  const [reschedDur, setReschedDur] = useState("60");

  const [reviewId, setReviewId] = useState<string | null>(null);
  const [reviewRating, setReviewRating] = useState("5");
  const [reviewTeaching, setReviewTeaching] = useState("5");
  const [reviewCommunication, setReviewCommunication] = useState("5");
  const [reviewReliability, setReviewReliability] = useState("5");
  const [reviewComment, setReviewComment] = useState("");

  const [disputeId, setDisputeId] = useState<string | null>(null);
  const [disputeReason, setDisputeReason] = useState("");

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const localTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "Local Time";

  const sessionsQuery = useQuery({
    queryKey: ["learning-sessions", statusFilter],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<LearningSessionPublic>>(
        "/learning-sessions",
        {
          params: statusFilter !== "all" ? { status: statusFilter } : undefined,
        }
      );
      return res.data;
    },
  });

  const skillsQuery = useQuery({
    queryKey: ["skills", "catalog"],
    queryFn: async () => {
      const res = await apiClient.get<SkillPublic[]>("/skills");
      return res.data;
    },
  });

  const peersQuery = useQuery({
    queryKey: ["discover", "students", "session-peers"],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<DiscoverStudentCard>>(
        "/discover/students",
        { params: { page_size: 24 } }
      );
      return res.data.items;
    },
  });

  const refreshAll = async () => {
    await queryClient.invalidateQueries({ queryKey: ["learning-sessions"] });
    await queryClient.invalidateQueries({ queryKey: ["notifications"] });
    await refreshSession();
  };

  const createMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/learning-sessions", {
        mentor_id: mentorId,
        skill_id: skillId || null,
        title: title.trim(),
        agenda: agenda.trim(),
        scheduled_start: new Date(startLocal).toISOString(),
        duration_minutes: Number(durationMinutes) || 60,
        session_format: sessionFormat,
        meeting_link: sessionFormat === "online" ? meetingLink.trim() || null : null,
        location: sessionFormat === "in_person" ? location.trim() || null : null,
        credit_cost: Number(creditCost) || 0,
      });
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setSuccessMsg("Learning session scheduled and availability recorded.");
      setShowScheduleForm(false);
      setTitle("");
      setAgenda("");
      await refreshAll();
    },
    onError: (err) => {
      setSuccessMsg(null);
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not schedule session.");
    },
  });

  const actionMutation = useMutation({
    mutationFn: async ({
      id,
      endpoint,
      body,
    }: {
      id: string;
      endpoint: "confirm-availability" | "confirm-completion" | "cancel";
      body?: Record<string, unknown>;
    }) => {
      await apiClient.post(`/learning-sessions/${id}/${endpoint}`, body ?? {});
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setSuccessMsg("Session updated.");
      await refreshAll();
    },
    onError: (err) => {
      setSuccessMsg(null);
      setErrorMsg(err instanceof ApiClientError ? err.message : "Action failed.");
    },
  });

  const rescheduleMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/learning-sessions/${id}/reschedule`, {
        scheduled_start: new Date(reschedStart).toISOString(),
        duration_minutes: Number(reschedDur) || 60,
      });
    },
    onSuccess: async () => {
      setReschedId(null);
      setErrorMsg(null);
      setSuccessMsg("Session rescheduled.");
      await refreshAll();
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not reschedule session.");
    },
  });

  const reviewMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/reputation/sessions/${id}/reviews`, {
        rating: Number(reviewRating),
        teaching_quality: Number(reviewTeaching),
        communication: Number(reviewCommunication),
        reliability: Number(reviewReliability),
        comment: reviewComment.trim() || null,
      });
    },
    onSuccess: async () => {
      setReviewId(null);
      setReviewComment("");
      setErrorMsg(null);
      setSuccessMsg("Multi-dimensional review submitted! Reputation & badges updated.");
      await queryClient.invalidateQueries({ queryKey: ["reputation"] });
      await queryClient.invalidateQueries({ queryKey: ["portfolio"] });
      await refreshAll();
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not submit review.");
    },
  });

  const disputeMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/learning-sessions/${id}/dispute`, {
        reason: disputeReason.trim(),
      });
    },
    onSuccess: async () => {
      setDisputeId(null);
      setDisputeReason("");
      setErrorMsg(null);
      setSuccessMsg("Session dispute submitted.");
      await refreshAll();
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not submit dispute.");
    },
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    if (!mentorId || !title.trim() || !agenda.trim() || !startLocal) return;
    createMutation.mutate();
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 border border-emerald-200 mb-2">
            <CalendarCheck2 className="h-3.5 w-3.5" aria-hidden="true" />
            Timezone-Aware Scheduling ({localTimezone})
          </div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Learning Sessions
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Schedule online or in-person peer sessions, prevent double-bookings, confirm
            completions, and leave verified reviews.
          </p>
        </div>

        <Button
          type="button"
          variant="navy"
          onClick={() => setShowScheduleForm((v) => !v)}
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          {showScheduleForm ? "Close Form" : "Schedule Session"}
        </Button>
      </div>

      <SectionSubnav items={LEARNING_SUBNAV} ariaLabel="My Learning sections" />

      <FeatureExplainer
        title="Learning Sessions"
        whatItDoes="A session is a planned learning meeting between two students."
        whenToUse="Use this after your learning request has been accepted, or to schedule a meeting directly with a peer. Both students must confirm completion before credits settle."
      />

      {errorMsg && <Alert variant="destructive">{errorMsg}</Alert>}
      {successMsg && <Alert variant="success">{successMsg}</Alert>}

      {showScheduleForm && (
        <Card className="border-emerald-200">
          <CardHeader>
            <CardTitle>Schedule a Learning Session</CardTitle>
            <CardDescription>
              Times entered in <strong>{localTimezone}</strong> are stored in UTC and checked for
              conflicts. Available credits: <strong>{user?.credit_balance ?? 10}</strong>
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="ls-mentor">Peer / Mentor</Label>
                  <select
                    id="ls-mentor"
                    value={mentorId}
                    onChange={(e) => setMentorId(e.target.value)}
                    required
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                  >
                    <option value="">Select peer...</option>
                    {peersQuery.data?.map((peer) => (
                      <option key={peer.id} value={peer.id}>
                        {peer.full_name} (@{peer.username})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="ls-skill">Skill Topic</Label>
                  <select
                    id="ls-skill"
                    value={skillId}
                    onChange={(e) => setSkillId(e.target.value)}
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                  >
                    <option value="">General / Choose skill...</option>
                    {skillsQuery.data?.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5 md:col-span-2">
                  <Label htmlFor="ls-title">Session Title</Label>
                  <Input
                    id="ls-title"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. FastAPI Async SQLAlchemy Walkthrough"
                    required
                    minLength={4}
                  />
                </div>

                <div className="space-y-1.5 md:col-span-2">
                  <Label htmlFor="ls-agenda">Learning Agenda</Label>
                  <textarea
                    id="ls-agenda"
                    value={agenda}
                    onChange={(e) => setAgenda(e.target.value)}
                    rows={2}
                    required
                    minLength={5}
                    placeholder="Topics to cover, prerequisites, or codebase questions..."
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="ls-start">Date & Start Time ({localTimezone})</Label>
                  <Input
                    id="ls-start"
                    type="datetime-local"
                    value={startLocal}
                    onChange={(e) => setStartLocal(e.target.value)}
                    required
                  />
                </div>

                <div className="grid grid-cols-3 gap-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="ls-duration">Duration (min)</Label>
                    <Input
                      id="ls-duration"
                      type="number"
                      min={15}
                      max={240}
                      value={durationMinutes}
                      onChange={(e) => setDurationMinutes(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="ls-format">Format</Label>
                    <select
                      id="ls-format"
                      value={sessionFormat}
                      onChange={(e) => setSessionFormat(e.target.value as SessionFormat)}
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm"
                    >
                      <option value="online">Online</option>
                      <option value="in_person">In-Person</option>
                    </select>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="ls-credits">Credits</Label>
                    <Input
                      id="ls-credits"
                      type="number"
                      min={0}
                      max={20}
                      value={creditCost}
                      onChange={(e) => setCreditCost(e.target.value)}
                    />
                  </div>
                </div>

                {sessionFormat === "online" ? (
                  <div className="space-y-1.5 md:col-span-2">
                    <Label htmlFor="ls-link">Meeting Link (optional)</Label>
                    <Input
                      id="ls-link"
                      value={meetingLink}
                      onChange={(e) => setMeetingLink(e.target.value)}
                      placeholder="https://meet.google.com/..."
                    />
                  </div>
                ) : (
                  <div className="space-y-1.5 md:col-span-2">
                    <Label htmlFor="ls-location">Campus Location</Label>
                    <Input
                      id="ls-location"
                      value={location}
                      onChange={(e) => setLocation(e.target.value)}
                      placeholder="e.g. Central Library Study Room 202"
                      required
                    />
                  </div>
                )}
              </div>

              <div className="flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={() => setShowScheduleForm(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="navy" disabled={createMutation.isPending}>
                  {createMutation.isPending ? "Scheduling..." : "Create & Confirm Availability"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-2">
        {["all", "requested", "scheduled", "confirmed", "completed", "cancelled", "disputed"].map(
          (st) => (
            <Button
              key={st}
              type="button"
              size="sm"
              variant={statusFilter === st ? "navy" : "outline"}
              className="capitalize"
              onClick={() => setStatusFilter(st)}
            >
              {st}
            </Button>
          )
        )}
      </div>

      {/* Sessions List */}
      {sessionsQuery.isLoading ? (
        <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white" />
      ) : !sessionsQuery.data || sessionsQuery.data.items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center space-y-3">
            <p className="text-sm text-slate-600">
              You don&apos;t have any scheduled learning sessions yet.
            </p>
            <Button variant="outline" size="sm" asChild>
              <Link to="/discover">Explore Learning Opportunities</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {sessionsQuery.data.items.map((sess) => {
            const isLearner = user?.id === sess.learner_id;
            const myAvailConfirmed = isLearner
              ? sess.learner_availability_confirmed
              : sess.mentor_availability_confirmed;
            const myCompleted = isLearner ? sess.learner_completed : sess.mentor_completed;

            return (
              <Card key={sess.id}>
                <CardContent className="p-5 space-y-4">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={isLearner ? "outline" : "default"}>
                          {isLearner ? "I'm Learning" : "I'm Teaching"}
                        </Badge>
                        {sess.skill && <Badge>{sess.skill.name}</Badge>}
                        <Badge variant="outline" className="uppercase">
                          {sess.status}
                        </Badge>
                        <Badge variant="muted" className="inline-flex items-center gap-1">
                          {sess.session_format === "online" ? (
                            <Video className="h-3 w-3" aria-hidden="true" />
                          ) : (
                            <MapPin className="h-3 w-3" aria-hidden="true" />
                          )}
                          {sess.session_format === "online" ? "Online" : "In-Person"}
                        </Badge>
                        <Badge variant="outline">{sess.credit_cost} credits</Badge>
                      </div>
                      <h2 className="font-display text-lg font-bold text-navy-900">
                        {sess.title || "Learning Session"}
                      </h2>
                      <p className="text-xs text-slate-500">
                        Learner: {sess.learner?.full_name ?? "Student"} · Mentor:{" "}
                        {sess.mentor?.full_name ?? "Mentor"}
                      </p>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      {sess.conversation_id && (
                        <Button size="sm" variant="outline" asChild>
                          <Link to={`/messages?conversation=${sess.conversation_id}`}>
                            <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                            Chat
                          </Link>
                        </Button>
                      )}

                      {(sess.status === "requested" || sess.status === "scheduled") &&
                        !myAvailConfirmed && (
                          <Button
                            type="button"
                            size="sm"
                            variant="navy"
                            onClick={() =>
                              actionMutation.mutate({
                                id: sess.id,
                                endpoint: "confirm-availability",
                              })
                            }
                          >
                            <Check className="h-3.5 w-3.5" aria-hidden="true" />
                            Confirm Availability
                          </Button>
                        )}

                      {(sess.status === "requested" ||
                        sess.status === "scheduled" ||
                        sess.status === "confirmed") && (
                        <>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              setReschedId((cur) => (cur === sess.id ? null : sess.id))
                            }
                          >
                            <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                            Reschedule
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              actionMutation.mutate({ id: sess.id, endpoint: "cancel" })
                            }
                          >
                            Cancel
                          </Button>
                        </>
                      )}

                      {(sess.status === "confirmed" || sess.status === "scheduled") &&
                        !myCompleted && (
                          <Button
                            type="button"
                            size="sm"
                            variant="default"
                            onClick={() =>
                              actionMutation.mutate({
                                id: sess.id,
                                endpoint: "confirm-completion",
                              })
                            }
                          >
                            Confirm Completed
                          </Button>
                        )}

                      {sess.status === "completed" && (
                        <Button
                          type="button"
                          size="sm"
                          variant="navy"
                          onClick={() => setReviewId((cur) => (cur === sess.id ? null : sess.id))}
                        >
                          <Star className="h-3.5 w-3.5" aria-hidden="true" />
                          Leave Review
                        </Button>
                      )}

                      {(sess.status === "confirmed" ||
                        sess.status === "scheduled" ||
                        sess.status === "completed") && (
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            setDisputeId((cur) => (cur === sess.id ? null : sess.id))
                          }
                        >
                          <AlertTriangle className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                          Dispute
                        </Button>
                      )}
                    </div>
                  </div>

                  {sess.agenda && <p className="text-sm text-slate-700">{sess.agenda}</p>}

                  <div className="flex flex-wrap items-center gap-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-700">
                    {sess.scheduled_start && (
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <Clock className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                        {new Date(sess.scheduled_start).toLocaleString()} ({sess.duration_minutes}{" "}
                        min)
                      </span>
                    )}
                    <span className="inline-flex items-center gap-1 text-slate-500">
                      <Globe className="h-3.5 w-3.5" aria-hidden="true" />
                      {localTimezone}
                    </span>
                    {sess.meeting_link && (
                      <a
                        href={sess.meeting_link}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="font-semibold text-emerald-700 underline"
                      >
                        Join Meeting
                      </a>
                    )}
                    {sess.location && (
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                        {sess.location}
                      </span>
                    )}
                  </div>

                  {reschedId === sess.id && (
                    <div className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-3">
                      <div className="space-y-1">
                        <Label htmlFor={`rs-start-${sess.id}`}>New Start ({localTimezone})</Label>
                        <Input
                          id={`rs-start-${sess.id}`}
                          type="datetime-local"
                          value={reschedStart}
                          onChange={(e) => setReschedStart(e.target.value)}
                        />
                      </div>
                      <div className="space-y-1">
                        <Label htmlFor={`rs-dur-${sess.id}`}>Duration (min)</Label>
                        <Input
                          id={`rs-dur-${sess.id}`}
                          type="number"
                          min={15}
                          max={240}
                          value={reschedDur}
                          onChange={(e) => setReschedDur(e.target.value)}
                        />
                      </div>
                      <div className="flex items-end gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="navy"
                          onClick={() => rescheduleMutation.mutate(sess.id)}
                        >
                          Save Time
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => setReschedId(null)}
                        >
                          Cancel
                        </Button>
                      </div>
                    </div>
                  )}

                  {reviewId === sess.id && (
                    <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
                      <div className="grid gap-2 sm:grid-cols-4">
                        <div className="space-y-1">
                          <Label htmlFor={`rv-overall-${sess.id}`} className="text-xs">
                            Overall
                          </Label>
                          <select
                            id={`rv-overall-${sess.id}`}
                            value={reviewRating}
                            onChange={(e) => setReviewRating(e.target.value)}
                            aria-label="Session overall rating"
                            className="h-9 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm"
                          >
                            <option value="5">5 / 5</option>
                            <option value="4">4 / 5</option>
                            <option value="3">3 / 5</option>
                            <option value="2">2 / 5</option>
                            <option value="1">1 / 5</option>
                          </select>
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor={`rv-teach-${sess.id}`} className="text-xs">
                            Teaching Quality
                          </Label>
                          <select
                            id={`rv-teach-${sess.id}`}
                            value={reviewTeaching}
                            onChange={(e) => setReviewTeaching(e.target.value)}
                            aria-label="Teaching quality rating"
                            className="h-9 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm"
                          >
                            <option value="5">5 / 5</option>
                            <option value="4">4 / 5</option>
                            <option value="3">3 / 5</option>
                            <option value="2">2 / 5</option>
                            <option value="1">1 / 5</option>
                          </select>
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor={`rv-comm-${sess.id}`} className="text-xs">
                            Communication
                          </Label>
                          <select
                            id={`rv-comm-${sess.id}`}
                            value={reviewCommunication}
                            onChange={(e) => setReviewCommunication(e.target.value)}
                            aria-label="Communication rating"
                            className="h-9 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm"
                          >
                            <option value="5">5 / 5</option>
                            <option value="4">4 / 5</option>
                            <option value="3">3 / 5</option>
                            <option value="2">2 / 5</option>
                            <option value="1">1 / 5</option>
                          </select>
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor={`rv-rel-${sess.id}`} className="text-xs">
                            Reliability
                          </Label>
                          <select
                            id={`rv-rel-${sess.id}`}
                            value={reviewReliability}
                            onChange={(e) => setReviewReliability(e.target.value)}
                            aria-label="Reliability rating"
                            className="h-9 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm"
                          >
                            <option value="5">5 / 5</option>
                            <option value="4">4 / 5</option>
                            <option value="3">3 / 5</option>
                            <option value="2">2 / 5</option>
                            <option value="1">1 / 5</option>
                          </select>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <Input
                          value={reviewComment}
                          onChange={(e) => setReviewComment(e.target.value)}
                          placeholder="Share specific feedback on teaching clarity, communication, or punctuality..."
                          className="flex-1"
                        />
                        <Button
                          type="button"
                          size="sm"
                          variant="navy"
                          disabled={reviewMutation.isPending}
                          onClick={() => reviewMutation.mutate(sess.id)}
                        >
                          Submit Review
                        </Button>
                      </div>
                    </div>
                  )}

                  {disputeId === sess.id && (
                    <div className="flex gap-2">
                      <Input
                        value={disputeReason}
                        onChange={(e) => setDisputeReason(e.target.value)}
                        placeholder="Explain reason for dispute..."
                      />
                      <Button
                        type="button"
                        size="sm"
                        variant="navy"
                        disabled={disputeReason.trim().length < 5}
                        onClick={() => disputeMutation.mutate(sess.id)}
                      >
                        Submit Dispute
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
