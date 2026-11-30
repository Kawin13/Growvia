import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Award,
  Ban,
  BookOpen,
  Building2,
  CalendarPlus,
  Clock,
  Flag,
  FolderGit2,
  Globe2,
  GraduationCap,
  Lock,
  MapPin,
  MessageSquare,
  ShieldCheck,
  Sparkles,
  Star,
  User,
} from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  BlockedUserInfo,
  LearningFormat,
  PublicStudentProfile,
  SkillPublic,
} from "@/types/api";

export function PublicProfilePage() {
  const { username } = useParams<{ username: string }>();
  const { user: currentUser } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [showRequestForm, setShowRequestForm] = useState(false);
  const [reqSkillId, setReqSkillId] = useState("");
  const [reqTitle, setReqTitle] = useState("");
  const [reqDescription, setReqDescription] = useState("");
  const [reqFormat, setReqFormat] = useState<LearningFormat>("one_on_one");
  const [reqError, setReqError] = useState<string | null>(null);
  const [reqSuccess, setReqSuccess] = useState<string | null>(null);
  const [showReportForm, setShowReportForm] = useState(false);
  const [reportReason, setReportReason] = useState("");
  const [reportDetails, setReportDetails] = useState("");

  const profileQuery = useQuery({
    queryKey: ["profiles", "public", username],
    enabled: Boolean(username),
    queryFn: async () => {
      const res = await apiClient.get<PublicStudentProfile>(`/profiles/${username}`);
      return res.data;
    },
  });

  const skillsCatalogQuery = useQuery({
    queryKey: ["skills", "catalog"],
    enabled: Boolean(currentUser),
    queryFn: async () => {
      const res = await apiClient.get<SkillPublic[]>("/skills");
      return res.data;
    },
  });

  const requestSessionMutation = useMutation({
    mutationFn: async (mentorId: string) => {
      await apiClient.post("/learning-requests", {
        mentor_id: mentorId,
        skill_id: reqSkillId,
        title: reqTitle.trim(),
        description: reqDescription.trim(),
        preferred_format: reqFormat,
        credit_cost: 1,
      });
    },
    onSuccess: async () => {
      setReqError(null);
      setReqSuccess("Learning request sent! Track its status in Requests & Notifications.");
      setShowRequestForm(false);
      setReqTitle("");
      setReqDescription("");
      await queryClient.invalidateQueries({ queryKey: ["learning-requests"] });
    },
    onError: (err) => {
      setReqSuccess(null);
      setReqError(
        err instanceof ApiClientError ? err.message : "Could not send learning request."
      );
    },
  });

  const blocksQuery = useQuery({
    queryKey: ["users", "blocks"],
    enabled: Boolean(currentUser),
    queryFn: async () => {
      const res = await apiClient.get<BlockedUserInfo[]>("/users/me/blocks");
      return res.data;
    },
  });

  const startChatMutation = useMutation({
    mutationFn: async (peerId: string) => {
      const res = await apiClient.post<{ id: string }>("/messages/conversations", {
        peer_id: peerId,
        kind: "direct",
      });
      return res.data.id;
    },
    onSuccess: (convId) => {
      navigate(`/messages?conversation=${convId}`);
    },
  });

  const blockMutation = useMutation({
    mutationFn: async (targetId: string) => {
      await apiClient.post(`/users/${targetId}/block`);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["users", "blocks"] });
      await queryClient.invalidateQueries({ queryKey: ["discover"] });
      navigate("/discover");
    },
  });

  if (profileQuery.isLoading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-12 text-sm text-slate-500">
        Loading student profile...
      </div>
    );
  }

  if (profileQuery.error || !profileQuery.data) {
    const errMsg =
      profileQuery.error instanceof ApiClientError
        ? profileQuery.error.message
        : "Student profile unavailable.";
    return (
      <div className="mx-auto max-w-lg px-4 py-16 space-y-4">
        <Alert variant="destructive">
          <Lock className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{errMsg}</span>
        </Alert>
        <Button variant="outline" asChild>
          <Link to="/">Return Home</Link>
        </Button>
      </div>
    );
  }

  const profile = profileQuery.data;
  const isOwner = currentUser?.id === profile.id;
  const isBlocked = blocksQuery.data?.some((b) => b.blocked_id === profile.id) ?? false;

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      {/* Header Card */}
      <Card>
        <CardContent className="p-6 sm:p-8">
          <div className="flex flex-col justify-between gap-6 sm:flex-row sm:items-start">
            <div className="flex items-start gap-5">
              <div className="h-20 w-20 shrink-0 overflow-hidden rounded-2xl border border-slate-200 bg-slate-100 flex items-center justify-center">
                {profile.avatar_url ? (
                  <img
                    src={profile.avatar_url}
                    alt={`${profile.full_name} avatar`}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  <User className="h-9 w-9 text-slate-400" aria-hidden="true" />
                )}
              </div>

              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="font-display text-2xl font-extrabold text-navy-900 sm:text-3xl">
                    {profile.full_name}
                  </h1>
                  <Badge variant="outline" className="capitalize">
                    {profile.profile_visibility.replace("_", " ")}
                  </Badge>
                </div>
                <p className="text-sm font-medium text-slate-500">@{profile.username}</p>

                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-sm text-slate-700">
                  {profile.college_name && (
                    <span className="inline-flex items-center gap-1.5">
                      <Building2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                      {profile.college_name}
                      {profile.college_verified && (
                        <ShieldCheck className="h-4 w-4 text-emerald-600" aria-label="Verified college" />
                      )}
                    </span>
                  )}
                  {(profile.degree || profile.branch) && (
                    <span className="inline-flex items-center gap-1.5">
                      <GraduationCap className="h-4 w-4 text-navy-700" aria-hidden="true" />
                      {[profile.degree, profile.branch].filter(Boolean).join(" · ")}
                      {profile.graduation_year ? ` (${profile.graduation_year})` : ""}
                    </span>
                  )}
                  {(profile.city || profile.state) && (
                    <span className="inline-flex items-center gap-1.5">
                      <MapPin className="h-4 w-4 text-slate-500" aria-hidden="true" />
                      {[profile.city, profile.state].filter(Boolean).join(", ")}
                    </span>
                  )}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" variant="outline" asChild>
                <Link to={`/portfolio/${profile.username}`}>Full Portfolio & Reviews</Link>
              </Button>
              {isOwner && (
                <Button variant="outline" asChild>
                  <Link to="/profile/edit">Edit Profile</Link>
                </Button>
              )}
              {currentUser && !isOwner && !isBlocked && (
                <>
                  <Button
                    type="button"
                    size="sm"
                    variant="navy"
                    onClick={() => {
                      setShowRequestForm((v) => !v);
                      if (!reqSkillId && profile.skills_offered.length > 0) {
                        setReqSkillId(profile.skills_offered[0].skill_id);
                      }
                    }}
                  >
                    <CalendarPlus className="h-3.5 w-3.5" aria-hidden="true" />
                    Request Learning Session
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={startChatMutation.isPending}
                    onClick={() => startChatMutation.mutate(profile.id)}
                  >
                    <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                    Message
                  </Button>
                  <Button size="sm" variant="outline" asChild>
                    <Link to={`/learning-sessions?mentor=${profile.id}`}>
                      Schedule Time
                    </Link>
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={blockMutation.isPending}
                    onClick={() => blockMutation.mutate(profile.id)}
                  >
                    <Ban className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                    Block Student
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => setShowReportForm((v) => !v)}
                  >
                    <Flag className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                    Report
                  </Button>
                </>
              )}
            </div>
          </div>

          {currentUser && !isOwner && showReportForm && (
            <form
              onSubmit={async (e: FormEvent) => {
                e.preventDefault();
                if (reportReason.trim().length < 3) return;
                try {
                  await apiClient.post(`/users/${profile.id}/report`, {
                    reason: reportReason.trim(),
                    details: reportDetails.trim() || null,
                  });
                  setShowReportForm(false);
                  setReportReason("");
                  setReportDetails("");
                  setReqError(null);
                  setReqSuccess("Student report submitted for moderation review.");
                } catch (err) {
                  setReqError(
                    err instanceof ApiClientError ? err.message : "Could not submit report."
                  );
                }
              }}
              className="mt-4 rounded-xl border border-amber-200 bg-amber-50/40 p-4 space-y-2.5"
            >
              <p className="text-xs font-semibold text-navy-900">Report Student Account</p>
              <Input
                value={reportReason}
                onChange={(e) => setReportReason(e.target.value)}
                placeholder="Reason (e.g. Spam, Harassment, Misrepresentation)"
                required
                minLength={3}
              />
              <Input
                value={reportDetails}
                onChange={(e) => setReportDetails(e.target.value)}
                placeholder="Additional details for moderators (optional)"
              />
              <Button type="submit" size="sm" variant="navy">
                Submit User Report
              </Button>
            </form>
          )}

          {reqSuccess && (
            <Alert variant="success" className="mt-4">
              {reqSuccess}{" "}
              <Link to="/requests" className="underline font-semibold ml-1">
                View Requests
              </Link>
            </Alert>
          )}
          {reqError && (
            <Alert variant="destructive" className="mt-4">
              {reqError}
            </Alert>
          )}

          {currentUser && !isOwner && showRequestForm && (
            <form
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                if (!reqSkillId || !reqTitle.trim() || !reqDescription.trim()) return;
                requestSessionMutation.mutate(profile.id);
              }}
              className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 space-y-3"
            >
              <p className="font-semibold text-sm text-navy-900">
                Request a 1-on-1 or Peer Session with {profile.full_name} (1 credit)
              </p>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="lr-skill">Skill Topic</Label>
                  <select
                    id="lr-skill"
                    value={reqSkillId}
                    onChange={(e) => setReqSkillId(e.target.value)}
                    required
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                  >
                    <option value="">Select skill...</option>
                    {profile.skills_offered.map((item) => (
                      <option key={item.id} value={item.skill_id}>
                        {item.skill.name} (Teaches · {item.proficiency})
                      </option>
                    ))}
                    {skillsCatalogQuery.data
                      ?.filter(
                        (s) => !profile.skills_offered.some((offered) => offered.skill_id === s.id)
                      )
                      .map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name}
                        </option>
                      ))}
                  </select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="lr-format">Session Format</Label>
                  <select
                    id="lr-format"
                    value={reqFormat}
                    onChange={(e) => setReqFormat(e.target.value as LearningFormat)}
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                  >
                    <option value="one_on_one">1-on-1</option>
                    <option value="group_study">Group Study</option>
                    <option value="project_based">Project-Based</option>
                    <option value="async_review">Async Review</option>
                    <option value="flexible">Flexible</option>
                  </select>
                </div>
              </div>
              <div className="space-y-1">
                <Label htmlFor="lr-title">Session Title</Label>
                <Input
                  id="lr-title"
                  value={reqTitle}
                  onChange={(e) => setReqTitle(e.target.value)}
                  placeholder="e.g. Help understanding Java inheritance & polymorphism"
                  required
                  minLength={5}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="lr-desc">What would you like to cover?</Label>
                <textarea
                  id="lr-desc"
                  value={reqDescription}
                  onChange={(e) => setReqDescription(e.target.value)}
                  rows={2}
                  required
                  minLength={10}
                  placeholder="Share goals, current level, and preferred timing..."
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setShowRequestForm(false)}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  variant="navy"
                  disabled={requestSessionMutation.isPending}
                >
                  {requestSessionMutation.isPending ? "Sending..." : "Send Learning Request"}
                </Button>
              </div>
            </form>
          )}

          {profile.bio && (
            <p className="mt-5 border-t border-slate-100 pt-4 text-sm leading-relaxed text-slate-700">
              {profile.bio}
            </p>
          )}
        </CardContent>
      </Card>

      {/* Skills Offered & Wanted */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Sparkles className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              Skills Offered
            </CardTitle>
            <CardDescription>Topics this student can teach or mentor peers on</CardDescription>
          </CardHeader>
          <CardContent>
            {profile.skills_offered.length === 0 ? (
              <p className="text-sm text-slate-500">No teaching skills listed yet.</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {profile.skills_offered.map((item) => (
                  <Badge key={item.id} className="py-1">
                    {item.skill.name} · <span className="capitalize">{item.proficiency}</span>
                  </Badge>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <BookOpen className="h-5 w-5 text-navy-800" aria-hidden="true" />
              Skills Wanted
            </CardTitle>
            <CardDescription>Focus areas this student is actively learning</CardDescription>
          </CardHeader>
          <CardContent>
            {profile.skills_wanted.length === 0 ? (
              <p className="text-sm text-slate-500">No learning skills listed yet.</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {profile.skills_wanted.map((item) => (
                  <Badge key={item.id} variant="outline" className="py-1">
                    {item.skill.name} · <span className="capitalize">{item.proficiency}</span>
                  </Badge>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Availability, Contributions, Ratings & Achievements */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm font-semibold text-slate-600">
              <Clock className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Availability & Format
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-1 text-sm">
            <p className="font-display text-xl font-bold text-navy-900">
              {profile.weekly_availability_hours} hrs/week
            </p>
            <p className="text-xs text-slate-600 capitalize">
              Format: {profile.preferred_learning_format.replaceAll("_", " ")}
            </p>
            <p className="text-xs text-slate-500 inline-flex items-center gap-1">
              <Globe2 className="h-3.5 w-3.5" aria-hidden="true" />
              {profile.preferred_language}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm font-semibold text-slate-600">
              <ShieldCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Verified Contributions
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="font-display text-2xl font-bold text-navy-900">
              {profile.verified_contributions_count}
            </p>
            <p className="text-xs text-slate-500">Completed peer sessions</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm font-semibold text-slate-600">
              <Star className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Peer Ratings
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="font-display text-2xl font-bold text-navy-900">
              {profile.average_rating !== null ? profile.average_rating.toFixed(1) : "No ratings yet"}
            </p>
            <p className="text-xs text-slate-500">{profile.reviews_count} verified reviews</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm font-semibold text-slate-600">
              <FolderGit2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Projects
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="font-display text-2xl font-bold text-navy-900">
              {profile.projects.length}
            </p>
            <p className="text-xs text-slate-500">Published squad projects</p>
          </CardContent>
        </Card>
      </div>

      {/* Achievements & Goals */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Award className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              Verified Achievements
            </CardTitle>
          </CardHeader>
          <CardContent>
            {profile.achievements.length === 0 ? (
              <p className="text-sm text-slate-500">No achievements unlocked yet.</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {profile.achievements.map((ach) => (
                  <Badge key={ach}>{ach}</Badge>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Learning Goals</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm leading-relaxed text-slate-600">
              {profile.learning_goals || "No learning goals added yet."}
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
