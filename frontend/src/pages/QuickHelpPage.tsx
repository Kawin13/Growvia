import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Clock,
  Edit3,
  ExternalLink,
  Flag,
  HelpCircle,
  History,
  MessageSquarePlus,
  Plus,
  Search,
  X,
  XCircle,
} from "lucide-react";
import { Link } from "react-router-dom";

import { DISCOVER_SUBNAV } from "@/app/layouts/navigation-config";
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
  AuditLogPublic,
  LearningFormat,
  PaginatedResponse,
  QuickHelpPublic,
  SkillProficiency,
  SkillPublic,
} from "@/types/api";

function defaultExpiryLocalInput(): string {
  const dt = new Date(Date.now() + 3 * 24 * 60 * 60 * 1000);
  const offset = dt.getTimezoneOffset() * 60000;
  return new Date(dt.getTime() - offset).toISOString().slice(0, 16);
}

export function QuickHelpPage() {
  const { isAuthenticated, user } = useAuth();
  const queryClient = useQueryClient();

  const [scope, setScope] = useState<"others" | "mine">("others");
  const [searchText, setSearchText] = useState("");
  const [skillFilter, setSkillFilter] = useState("");
  const [difficultyFilter, setDifficultyFilter] = useState<"" | SkillProficiency>("");
  const [page, setPage] = useState(1);

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [skillId, setSkillId] = useState("");
  const [difficultyLevel, setDifficultyLevel] = useState<SkillProficiency>("beginner");
  const [preferredFormat, setPreferredFormat] = useState<LearningFormat>("one_on_one");
  const [preferredDate, setPreferredDate] = useState("");
  const [availabilityNotes, setAvailabilityNotes] = useState("");
  const [attachmentUrl, setAttachmentUrl] = useState("");
  const [expiresAt, setExpiresAt] = useState<string>(defaultExpiryLocalInput);
  const [creditCost, setCreditCost] = useState("0");

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editNotes, setEditNotes] = useState("");

  const [interestOpenId, setInterestOpenId] = useState<string | null>(null);
  const [interestMsg, setInterestMsg] = useState("");

  const [reportOpenId, setReportOpenId] = useState<string | null>(null);
  const [reportReason, setReportReason] = useState("");

  const [auditOpenId, setAuditOpenId] = useState<string | null>(null);
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null);

  const effectiveScope = isAuthenticated ? scope : "others";

  const skillsQuery = useQuery({
    queryKey: ["skills", "catalog"],
    queryFn: async () => {
      const res = await apiClient.get<SkillPublic[]>("/skills");
      return res.data;
    },
  });

  const quickHelpQuery = useQuery({
    queryKey: [
      "quick-help",
      effectiveScope,
      searchText,
      skillFilter,
      difficultyFilter,
      page,
    ],
    queryFn: async () => {
      const params: Record<string, string | number> = {
        scope: effectiveScope,
        status: effectiveScope === "mine" ? "all" : "open",
        page,
        page_size: 12,
      };
      if (searchText.trim()) params.q = searchText.trim();
      if (skillFilter) params.skill_id = skillFilter;
      if (difficultyFilter) params.difficulty_level = difficultyFilter;
      const res = await apiClient.get<PaginatedResponse<QuickHelpPublic>>("/quick-help", {
        params,
      });
      return res.data;
    },
  });

  const auditQuery = useQuery({
    queryKey: ["quick-help", "audit", auditOpenId],
    enabled: Boolean(auditOpenId),
    queryFn: async () => {
      const res = await apiClient.get<AuditLogPublic[]>(`/quick-help/${auditOpenId}/audit`);
      return res.data;
    },
  });

  const refreshList = async () => {
    await queryClient.invalidateQueries({ queryKey: ["quick-help"] });
    await queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };

  const createMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/quick-help", {
        title: title.trim(),
        description: description.trim(),
        skill_id: skillId,
        difficulty_level: difficultyLevel,
        preferred_format: preferredFormat,
        preferred_date: preferredDate ? new Date(preferredDate).toISOString() : null,
        availability_notes: availabilityNotes.trim() || null,
        attachment_url: attachmentUrl.trim() || null,
        expires_at: new Date(expiresAt).toISOString(),
        credit_cost: Number(creditCost) || 0,
      });
    },
    onSuccess: async () => {
      setBannerError(null);
      setBannerSuccess("Quick Help request published.");
      setTitle("");
      setDescription("");
      setAvailabilityNotes("");
      setAttachmentUrl("");
      setShowCreateForm(false);
      setScope("mine");
      await refreshList();
    },
    onError: (err) => {
      setBannerSuccess(null);
      setBannerError(
        err instanceof ApiClientError ? err.message : "Could not publish Quick Help request."
      );
    },
  });

  const editMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.patch(`/quick-help/${id}`, {
        availability_notes: editNotes.trim() || null,
      });
    },
    onSuccess: async () => {
      setEditingId(null);
      setBannerError(null);
      setBannerSuccess("Quick Help request updated.");
      await refreshList();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Failed to update request.");
    },
  });

  const statusActionMutation = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: "close" | "cancel" }) => {
      await apiClient.post(`/quick-help/${id}/${action}`);
    },
    onSuccess: async () => {
      setBannerError(null);
      setBannerSuccess("Request status updated.");
      await refreshList();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Action failed.");
    },
  });

  const interestMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/quick-help/${id}/interest`, {
        message: interestMsg.trim(),
      });
    },
    onSuccess: async () => {
      setInterestOpenId(null);
      setInterestMsg("");
      setBannerError(null);
      setBannerSuccess("Your offer to help has been sent.");
      await refreshList();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Could not send offer.");
    },
  });

  const respondMutation = useMutation({
    mutationFn: async ({
      requestId,
      interestId,
      action,
    }: {
      requestId: string;
      interestId: string;
      action: "accept" | "reject";
    }) => {
      await apiClient.post(`/quick-help/${requestId}/interests/${interestId}/respond`, {
        action,
      });
    },
    onSuccess: async (_data, vars) => {
      setBannerError(null);
      setBannerSuccess(
        vars.action === "accept"
          ? "Helper accepted! Manage scheduling in Requests & Sessions."
          : "Response declined."
      );
      await refreshList();
      await queryClient.invalidateQueries({ queryKey: ["learning-requests"] });
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Could not process response.");
    },
  });

  const reportMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/quick-help/${id}/report`, {
        reason: reportReason.trim(),
      });
    },
    onSuccess: async () => {
      setReportOpenId(null);
      setReportReason("");
      setBannerError(null);
      setBannerSuccess("Report submitted to moderation.");
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Could not submit report.");
    },
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !description.trim() || !skillId) return;
    createMutation.mutate();
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 border border-emerald-200 mb-2">
            <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
            Peer Quick Help Board
          </div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Quick Help Requests
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Publish a focused topic question or help a fellow student solve a blocker together.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isAuthenticated && (
            <>
              <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-white p-1">
                <Button
                  type="button"
                  size="sm"
                  variant={effectiveScope === "others" ? "navy" : "ghost"}
                  onClick={() => {
                    setScope("others");
                    setPage(1);
                  }}
                >
                  Browse Peers
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant={effectiveScope === "mine" ? "navy" : "ghost"}
                  onClick={() => {
                    setScope("mine");
                    setPage(1);
                  }}
                >
                  My Requests
                </Button>
              </div>
              <Button
                type="button"
                variant="default"
                onClick={() => setShowCreateForm((v) => !v)}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                {showCreateForm ? "Hide Form" : "Ask for Quick Help"}
              </Button>
            </>
          )}
          {!isAuthenticated && (
            <Button asChild variant="navy">
              <Link to="/sign-in">Sign in to post or help</Link>
            </Button>
          )}
        </div>
      </div>

      <SectionSubnav items={DISCOVER_SUBNAV} ariaLabel="Discover sections" />

      <FeatureExplainer
        title="Get Quick Help"
        whatItDoes="Ask another student for help with a specific question or problem."
        whenToUse="Use this when you need a quick explanation rather than a full learning arrangement."
      />

      {bannerError && <Alert variant="destructive">{bannerError}</Alert>}
      {bannerSuccess && <Alert variant="success">{bannerSuccess}</Alert>}

      {/* Publish Quick Help Form */}
      {isAuthenticated && showCreateForm && (
        <Card className="border-emerald-200">
          <CardHeader>
            <CardTitle>Publish a Quick Help Request</CardTitle>
            <CardDescription>
              Be specific so skilled peers can respond with targeted help. Available credits:{" "}
              <strong>{user?.credit_balance ?? 10}</strong>
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-1.5 md:col-span-2">
                  <Label htmlFor="qh-title">Request Title</Label>
                  <Input
                    id="qh-title"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. I need help understanding Java inheritance."
                    required
                    minLength={5}
                  />
                </div>

                <div className="space-y-1.5 md:col-span-2">
                  <Label htmlFor="qh-description">Description</Label>
                  <textarea
                    id="qh-description"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    rows={3}
                    required
                    minLength={10}
                    placeholder="Describe what you've tried and where you're stuck..."
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="qh-skill">Required Skill</Label>
                  <select
                    id="qh-skill"
                    value={skillId}
                    onChange={(e) => setSkillId(e.target.value)}
                    required
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                  >
                    <option value="">Select skill...</option>
                    {skillsQuery.data?.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="qh-difficulty">Difficulty</Label>
                    <select
                      id="qh-difficulty"
                      value={difficultyLevel}
                      onChange={(e) => setDifficultyLevel(e.target.value as SkillProficiency)}
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                    >
                      <option value="beginner">Beginner</option>
                      <option value="intermediate">Intermediate</option>
                      <option value="advanced">Advanced</option>
                    </select>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="qh-format">Format</Label>
                    <select
                      id="qh-format"
                      value={preferredFormat}
                      onChange={(e) => setPreferredFormat(e.target.value as LearningFormat)}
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

                <div className="space-y-1.5">
                  <Label htmlFor="qh-pref-date">Preferred Date & Time (optional)</Label>
                  <Input
                    id="qh-pref-date"
                    type="datetime-local"
                    value={preferredDate}
                    onChange={(e) => setPreferredDate(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="qh-expiry">Request Expiry</Label>
                  <Input
                    id="qh-expiry"
                    type="datetime-local"
                    value={expiresAt}
                    onChange={(e) => setExpiresAt(e.target.value)}
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="qh-avail">Availability Notes</Label>
                  <Input
                    id="qh-avail"
                    value={availabilityNotes}
                    onChange={(e) => setAvailabilityNotes(e.target.value)}
                    placeholder="e.g. Weekdays 6-9 PM IST"
                  />
                </div>

                <div className="grid grid-cols-3 gap-3">
                  <div className="space-y-1.5 col-span-2">
                    <Label htmlFor="qh-attachment">Attachment URL (optional)</Label>
                    <Input
                      id="qh-attachment"
                      value={attachmentUrl}
                      onChange={(e) => setAttachmentUrl(e.target.value)}
                      placeholder="https://gist.github.com/..."
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="qh-credits">Credits</Label>
                    <Input
                      id="qh-credits"
                      type="number"
                      min={0}
                      max={20}
                      value={creditCost}
                      onChange={(e) => setCreditCost(e.target.value)}
                    />
                  </div>
                </div>
              </div>

              <div className="flex justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setShowCreateForm(false)}
                >
                  Cancel
                </Button>
                <Button type="submit" variant="navy" disabled={createMutation.isPending}>
                  {createMutation.isPending ? "Publishing..." : "Publish Request"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Search & Filters */}
      <Card>
        <CardContent className="p-4 grid gap-3 sm:grid-cols-3">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <Input
              value={searchText}
              onChange={(e) => {
                setSearchText(e.target.value);
                setPage(1);
              }}
              placeholder="Search Quick Help topics..."
              className="pl-9"
              aria-label="Search Quick Help topics"
            />
          </div>

          <select
            value={skillFilter}
            onChange={(e) => {
              setSkillFilter(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by skill"
            className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
          >
            <option value="">All Skills</option>
            {skillsQuery.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>

          <select
            value={difficultyFilter}
            onChange={(e) => {
              setDifficultyFilter(e.target.value as "" | SkillProficiency);
              setPage(1);
            }}
            aria-label="Filter by difficulty"
            className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
          >
            <option value="">Any Difficulty</option>
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
        </CardContent>
      </Card>

      {/* List */}
      {quickHelpQuery.isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-52 animate-pulse rounded-xl border border-slate-200 bg-white" />
          ))}
        </div>
      ) : !quickHelpQuery.data || quickHelpQuery.data.items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-sm text-slate-600">
            No Quick Help requests match these filters right now.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {quickHelpQuery.data.items.map((item) => {
            const isOwner = user?.id === item.requester_id;
            return (
              <Card key={item.id} className="flex flex-col justify-between">
                <CardContent className="p-5 space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5 mb-1.5">
                        <Badge>{item.skill.name}</Badge>
                        <Badge variant="outline" className="capitalize">
                          {item.difficulty_level}
                        </Badge>
                        <Badge variant="muted" className="uppercase text-[11px]">
                          {item.status.replace("_", " ")}
                        </Badge>
                      </div>
                      <h2 className="font-display text-lg font-bold text-navy-900">{item.title}</h2>
                    </div>
                    {item.credit_cost > 0 && (
                      <Badge variant="outline">{item.credit_cost} credits</Badge>
                    )}
                  </div>

                  <p className="text-sm text-slate-700 leading-relaxed">{item.description}</p>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                    {item.requester && (
                      <Link
                        to={`/u/${item.requester.username}`}
                        className="font-semibold text-navy-800 hover:underline"
                      >
                        By {item.requester.full_name}
                      </Link>
                    )}
                    <span className="capitalize">{item.preferred_format.replace(/_/g, " ")}</span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                      Expires {new Date(item.expires_at).toLocaleDateString()}
                    </span>
                    <span>{item.interests_count} offers</span>
                  </div>

                  {item.availability_notes && (
                    <p className="text-xs text-slate-600">
                      <strong>Availability:</strong> {item.availability_notes}
                    </p>
                  )}

                  {item.attachment_url && (
                    <a
                      href={item.attachment_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline"
                    >
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      View attachment
                    </a>
                  )}

                  {/* Owner controls */}
                  {isOwner && (
                    <div className="space-y-3 border-t border-slate-100 pt-3">
                      {editingId === item.id ? (
                        <div className="flex gap-2">
                          <Input
                            value={editNotes}
                            onChange={(e) => setEditNotes(e.target.value)}
                            placeholder="Updated availability notes..."
                          />
                          <Button
                            type="button"
                            size="sm"
                            variant="navy"
                            onClick={() => editMutation.mutate(item.id)}
                          >
                            Save
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => setEditingId(null)}
                          >
                            Cancel
                          </Button>
                        </div>
                      ) : (
                        <div className="flex flex-wrap gap-2">
                          {item.status === "open" && (
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                setEditingId(item.id);
                                setEditNotes(item.availability_notes || "");
                              }}
                            >
                              <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                              Edit Notes
                            </Button>
                          )}
                          {(item.status === "open" || item.status === "in_progress") && (
                            <>
                              <Button
                                type="button"
                                size="sm"
                                variant="outline"
                                onClick={() =>
                                  statusActionMutation.mutate({ id: item.id, action: "close" })
                                }
                              >
                                Close
                              </Button>
                              <Button
                                type="button"
                                size="sm"
                                variant="outline"
                                onClick={() =>
                                  statusActionMutation.mutate({ id: item.id, action: "cancel" })
                                }
                              >
                                <XCircle className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                                Cancel
                              </Button>
                            </>
                          )}
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              setAuditOpenId((cur) => (cur === item.id ? null : item.id))
                            }
                          >
                            <History className="h-3.5 w-3.5" aria-hidden="true" />
                            Audit
                          </Button>
                        </div>
                      )}

                      {/* Incoming Helper Offers */}
                      {item.interests.length > 0 && (
                        <div className="space-y-2 rounded-lg bg-slate-50 p-3">
                          <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
                            Peer Responses ({item.interests.length})
                          </p>
                          {item.interests.map((intr) => (
                            <div
                              key={intr.id}
                              className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-white p-2.5 text-xs sm:flex-row sm:items-center sm:justify-between"
                            >
                              <div>
                                <p className="font-semibold text-navy-900">
                                  {intr.helper?.full_name ?? "Peer"} ·{" "}
                                  <span className="uppercase">{intr.status}</span>
                                </p>
                                <p className="text-slate-600">{intr.message}</p>
                              </div>
                              {item.status === "open" && intr.status === "pending" && (
                                <div className="flex gap-1.5 shrink-0">
                                  <Button
                                    type="button"
                                    size="sm"
                                    variant="navy"
                                    onClick={() =>
                                      respondMutation.mutate({
                                        requestId: item.id,
                                        interestId: intr.id,
                                        action: "accept",
                                      })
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
                                      respondMutation.mutate({
                                        requestId: item.id,
                                        interestId: intr.id,
                                        action: "reject",
                                      })
                                    }
                                  >
                                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                                    Reject
                                  </Button>
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Peer helper actions */}
                  {isAuthenticated && !isOwner && (
                    <div className="space-y-2 border-t border-slate-100 pt-3">
                      <div className="flex flex-wrap items-center gap-2">
                        {item.status === "open" && !item.viewer_has_expressed_interest && (
                          <Button
                            type="button"
                            size="sm"
                            variant="navy"
                            onClick={() =>
                              setInterestOpenId((cur) => (cur === item.id ? null : item.id))
                            }
                          >
                            <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                            Express Interest
                          </Button>
                        )}
                        {item.viewer_has_expressed_interest && (
                          <Badge variant="default">Interest Sent</Badge>
                        )}
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            setReportOpenId((cur) => (cur === item.id ? null : item.id))
                          }
                        >
                          <Flag className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
                          Report
                        </Button>
                      </div>

                      {interestOpenId === item.id && (
                        <div className="flex gap-2">
                          <Input
                            value={interestMsg}
                            onChange={(e) => setInterestMsg(e.target.value)}
                            placeholder="Share how you can help..."
                          />
                          <Button
                            type="button"
                            size="sm"
                            variant="navy"
                            disabled={interestMsg.trim().length < 5}
                            onClick={() => interestMutation.mutate(item.id)}
                          >
                            Send
                          </Button>
                        </div>
                      )}

                      {reportOpenId === item.id && (
                        <div className="flex gap-2">
                          <Input
                            value={reportReason}
                            onChange={(e) => setReportReason(e.target.value)}
                            placeholder="Reason for reporting..."
                          />
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={reportReason.trim().length < 3}
                            onClick={() => reportMutation.mutate(item.id)}
                          >
                            Submit
                          </Button>
                        </div>
                      )}
                    </div>
                  )}

                  {auditOpenId === item.id && auditQuery.data && (
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                      <p className="font-bold text-slate-700">Audit Trail</p>
                      {auditQuery.data.map((entry) => (
                        <p key={entry.id} className="text-slate-600">
                          • <span className="font-semibold">{entry.action}</span>{" "}
                          {entry.to_status ? `→ ${entry.to_status}` : ""} (
                          {new Date(entry.created_at).toLocaleString()})
                        </p>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {quickHelpQuery.data && quickHelpQuery.data.total_pages > 1 && (
        <div className="flex items-center justify-between pt-2">
          <p className="text-xs text-slate-600">
            Page {quickHelpQuery.data.page} of {quickHelpQuery.data.total_pages}
          </p>
          <div className="flex gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Previous
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={page >= quickHelpQuery.data.total_pages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
