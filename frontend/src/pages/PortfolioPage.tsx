import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Award,
  BookOpen,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  Eye,
  EyeOff,
  FileCode2,
  FolderGit2,
  Lock,
  Plus,
  Share2,
  ShieldCheck,
  Sparkles,
  Star,
  Trash2,
  Trophy,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { GROWTH_SUBNAV } from "@/app/layouts/navigation-config";
import { SectionSubnav } from "@/components/common/TabBar";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient, ensureAccessToken } from "@/lib/api-client";
import type {
  BadgeDefinitionPublic,
  PortfolioItemPublic,
  PortfolioItemType,
  PublicPortfolioBundle,
  SkillPublic,
} from "@/types/api";

const ITEM_TYPE_LABELS: Record<PortfolioItemType, string> = {
  project: "Project",
  certification: "Certification",
  achievement: "Achievement",
  learning_milestone: "Learning Milestone",
  completed_challenge: "Completed Challenge",
};

function formatRating(value: number | null): string {
  return value === null ? "No reviews yet" : `${value.toFixed(2)} / 5`;
}

export function PortfolioPage() {
  const { username } = useParams<{ username: string }>();
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();

  const targetUsername = username ?? currentUser?.username ?? "";
  const isOwner = Boolean(
    currentUser && targetUsername && currentUser.username.toLowerCase() === targetUsername.toLowerCase()
  );

  const [itemType, setItemType] = useState<PortfolioItemType>("project");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [issuer, setIssuer] = useState("");
  const [externalUrl, setExternalUrl] = useState("");
  const [skillId, setSkillId] = useState("");
  const [achievedAt, setAchievedAt] = useState("");
  const [isPublic, setIsPublic] = useState(true);

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [copiedShare, setCopiedShare] = useState(false);

  const bundleQuery = useQuery({
    queryKey: ["portfolio", "bundle", targetUsername],
    enabled: Boolean(targetUsername),
    queryFn: async () => {
      const res = await apiClient.get<PublicPortfolioBundle>(`/portfolio/${targetUsername}`);
      return res.data;
    },
  });

  const badgeCatalogQuery = useQuery({
    queryKey: ["reputation", "badges", "catalog"],
    queryFn: async () => {
      const res = await apiClient.get<BadgeDefinitionPublic[]>("/reputation/badges");
      return res.data;
    },
  });

  const skillsQuery = useQuery({
    queryKey: ["skills", "catalog", "portfolio"],
    enabled: isOwner,
    queryFn: async () => {
      const res = await apiClient.get<SkillPublic[]>("/skills");
      return res.data;
    },
  });

  const refreshPortfolio = async () => {
    await queryClient.invalidateQueries({ queryKey: ["portfolio", "bundle", targetUsername] });
    await queryClient.invalidateQueries({ queryKey: ["reputation"] });
  };

  const createItemMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post<PortfolioItemPublic>("/portfolio/me/items", {
        item_type: itemType,
        title: title.trim(),
        description: description.trim(),
        organization_or_issuer: issuer.trim() || null,
        external_url: externalUrl.trim() || null,
        skill_id: skillId || null,
        achieved_at: achievedAt || null,
        is_public: isPublic,
      });
    },
    onSuccess: async () => {
      setTitle("");
      setDescription("");
      setIssuer("");
      setExternalUrl("");
      setAchievedAt("");
      setErrorMsg(null);
      setSuccessMsg("Portfolio entry saved and evaluated for badge eligibility.");
      await refreshPortfolio();
    },
    onError: (err) => {
      setSuccessMsg(null);
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Could not add portfolio entry."
      );
    },
  });

  const toggleVisibilityMutation = useMutation({
    mutationFn: async ({ itemId, nextPublic }: { itemId: string; nextPublic: boolean }) => {
      await apiClient.patch(`/portfolio/me/items/${itemId}`, { is_public: nextPublic });
    },
    onSuccess: async () => {
      setErrorMsg(null);
      await refreshPortfolio();
    },
    onError: (err) => {
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Could not update item visibility."
      );
    },
  });

  const deleteItemMutation = useMutation({
    mutationFn: async (itemId: string) => {
      await apiClient.delete(`/portfolio/me/items/${itemId}`);
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setSuccessMsg("Portfolio entry removed.");
      await refreshPortfolio();
    },
    onError: (err) => {
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Could not remove portfolio entry."
      );
    },
  });

  const handleAddItem = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !description.trim()) return;
    createItemMutation.mutate();
  };

  const handleShareCopy = async (sharePath: string) => {
    const url = `${window.location.origin}${sharePath}`;
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(url);
    }
    setCopiedShare(true);
    setTimeout(() => setCopiedShare(false), 2500);
  };

  const handleDownload = async (format: "markdown" | "json") => {
    if (!targetUsername) return;
    setErrorMsg(null);
    try {
      const token = await ensureAccessToken();
      const base = apiClient.defaults.baseURL || "/api/v1";
      const response = await fetch(
        `${base}/portfolio/${encodeURIComponent(targetUsername)}/export?format=${format}`,
        {
          headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        }
      );
      if (!response.ok) {
        throw new Error(`Export failed with HTTP ${response.status}`);
      }
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = `growvia-portfolio-${targetUsername}.${format === "json" ? "json" : "md"}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not export portfolio.");
    }
  };

  if (bundleQuery.isLoading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12 text-sm text-slate-600">
        Loading verified reputation and portfolio...
      </div>
    );
  }

  if (bundleQuery.isError || !bundleQuery.data) {
    const msg =
      bundleQuery.error instanceof ApiClientError
        ? bundleQuery.error.message
        : "This portfolio could not be loaded or is restricted by privacy settings.";
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 space-y-4">
        <Alert variant="destructive">
          <div className="flex items-center gap-2">
            <Lock className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{msg}</span>
          </div>
        </Alert>
        <Button variant="outline" asChild>
          <Link to="/discover">Back to Discovery</Link>
        </Button>
      </div>
    );
  }

  const bundle = bundleQuery.data;
  const rep = bundle.reputation;
  const earnedSlugs = new Set(rep.badges.map((b) => b.badge.slug));

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 border border-emerald-200 mb-2">
            <Award className="h-3.5 w-3.5" aria-hidden="true" />
            Verified Reputation & Student Portfolio
          </div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            {bundle.full_name}
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            @{bundle.username}
            {bundle.college_name ? ` · ${bundle.college_name}` : ""}
            {bundle.degree || bundle.branch
              ? ` · ${[bundle.degree, bundle.branch].filter(Boolean).join(" / ")}`
              : ""}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Badge variant="outline" className="capitalize">
              Visibility: {bundle.profile_visibility.replace("_", " ")}
            </Badge>
            {bundle.college_verified && (
              <Badge variant="default" className="gap-1">
                <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                Verified Campus Member
              </Badge>
            )}
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void handleShareCopy(bundle.share_path)}
          >
            {copiedShare ? (
              <>
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                Link Copied
              </>
            ) : (
              <>
                <Share2 className="h-3.5 w-3.5" aria-hidden="true" />
                Share Portfolio Link
              </>
            )}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void handleDownload("markdown")}
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Download Markdown
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void handleDownload("json")}
          >
            <FileCode2 className="h-3.5 w-3.5" aria-hidden="true" />
            Download JSON
          </Button>
          {isOwner && (
            <Button variant="navy" size="sm" asChild>
              <Link to="/profile/edit">Privacy Settings</Link>
            </Button>
          )}
        </div>
      </div>

      {isOwner && <SectionSubnav items={GROWTH_SUBNAV} ariaLabel="My Growth sections" />}

      {errorMsg && (
        <Alert variant="destructive">
          <p>{errorMsg}</p>
        </Alert>
      )}
      {successMsg && (
        <Alert className="border-emerald-200 bg-emerald-50 text-emerald-950">
          <p>{successMsg}</p>
        </Alert>
      )}

      {/* Reputation Overview Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="border-emerald-200 bg-emerald-50/40">
          <CardHeader className="pb-2">
            <CardDescription>Reputation Score</CardDescription>
            <CardTitle className="text-3xl font-extrabold text-navy-900">
              {rep.reputation_score.toFixed(1)}
              <span className="text-sm font-medium text-slate-500"> / 100</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600">
            Weighted by peer review quality, verified teaching, and reliability.
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Verified Sessions</CardDescription>
            <CardTitle className="text-2xl font-bold text-navy-900">
              {rep.completed_sessions_count}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600">
            {rep.teaching_contributions_count} taught · {rep.learning_sessions_count} learned ·{" "}
            {rep.reliability_rate !== null
              ? `${Math.round(rep.reliability_rate * 100)}% reliability`
              : "No completed/cancelled history yet"}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Peer Ratings ({rep.reviews_count})</CardDescription>
            <CardTitle className="flex items-center gap-1.5 text-2xl font-bold text-navy-900">
              <Star className="h-5 w-5 text-amber-500" aria-hidden="true" />
              {rep.average_overall_rating !== null
                ? `${rep.average_overall_rating.toFixed(2)} / 5`
                : "No ratings"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600">
            Teach: {formatRating(rep.average_teaching_quality)} · Comm:{" "}
            {formatRating(rep.average_communication)}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Earned Badges</CardDescription>
            <CardTitle className="flex items-center gap-1.5 text-2xl font-bold text-navy-900">
              <Trophy className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              {rep.earned_badges_count}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600">
            Awarded automatically only after verified database milestones.
          </CardContent>
        </Card>
      </div>

      {/* Earned & Available Badges */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Platform Badges</CardTitle>
          <CardDescription>
            Badges are unlocked strictly through verified sessions, reviews, and portfolio contributions.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {(badgeCatalogQuery.data ?? []).map((badgeDef) => {
            const earned = rep.badges.find((b) => b.badge.slug === badgeDef.slug);
            const isEarned = earnedSlugs.has(badgeDef.slug);
            return (
              <div
                key={badgeDef.id}
                className={`rounded-xl border p-3.5 ${
                  isEarned
                    ? "border-emerald-300 bg-emerald-50/50"
                    : "border-slate-200 bg-slate-50/60 opacity-80"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm text-navy-900">{badgeDef.name}</span>
                  <Badge variant={isEarned ? "default" : "outline"} className="capitalize">
                    {isEarned ? "Earned" : badgeDef.tier}
                  </Badge>
                </div>
                <p className="mt-1 text-xs text-slate-600">{badgeDef.description}</p>
                <p className="mt-2 text-[11px] font-medium text-slate-500">
                  Criteria: {badgeDef.criteria_summary}
                </p>
                {earned && (
                  <p className="mt-1 text-[11px] font-semibold text-emerald-700">
                    Awarded on {new Date(earned.awarded_at).toLocaleDateString()}
                  </p>
                )}
              </div>
            );
          })}
        </CardContent>
      </Card>

      {/* Owner Add Portfolio Entry Form */}
      {isOwner && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Plus className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Add Portfolio Entry
            </CardTitle>
            <CardDescription>
              Showcase projects, certifications, achievements, learning milestones, and completed
              challenges. Self-added credentials are clearly labeled as self-reported.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAddItem} className="grid gap-4 md:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pf-type">Entry Type</Label>
                <select
                  id="pf-type"
                  value={itemType}
                  onChange={(e) => setItemType(e.target.value as PortfolioItemType)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  <option value="project">Project</option>
                  <option value="certification">Certification</option>
                  <option value="achievement">Achievement</option>
                  <option value="learning_milestone">Learning Milestone</option>
                  <option value="completed_challenge">Completed Challenge</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pf-title">Title</Label>
                <Input
                  id="pf-title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Distributed Task Queue in Python"
                  required
                  minLength={3}
                />
              </div>

              <div className="space-y-1.5 md:col-span-2">
                <Label htmlFor="pf-desc">Description & Impact</Label>
                <textarea
                  id="pf-desc"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={2}
                  required
                  minLength={5}
                  placeholder="Describe what you built, learned, or achieved..."
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pf-issuer">Organization / Issuer (optional)</Label>
                <Input
                  id="pf-issuer"
                  value={issuer}
                  onChange={(e) => setIssuer(e.target.value)}
                  placeholder="e.g. Smart India Hackathon / NPTEL"
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pf-url">Reference / Repo URL (optional)</Label>
                <Input
                  id="pf-url"
                  type="url"
                  value={externalUrl}
                  onChange={(e) => setExternalUrl(e.target.value)}
                  placeholder="https://github.com/..."
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pf-skill">Related Skill (optional)</Label>
                <select
                  id="pf-skill"
                  value={skillId}
                  onChange={(e) => setSkillId(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  <option value="">None / General</option>
                  {(skillsQuery.data ?? []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="pf-date">Date (optional)</Label>
                  <Input
                    id="pf-date"
                    type="date"
                    value={achievedAt}
                    onChange={(e) => setAchievedAt(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5 flex flex-col justify-end pb-2">
                  <label className="inline-flex items-center gap-2 text-sm font-medium text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={isPublic}
                      onChange={(e) => setIsPublic(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-300"
                    />
                    Public on portfolio
                  </label>
                </div>
              </div>

              <div className="md:col-span-2 flex justify-end">
                <Button type="submit" disabled={createItemMutation.isPending}>
                  {createItemMutation.isPending ? "Saving..." : "Add Portfolio Entry"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Skills + Portfolio Items */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Sparkles className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Skills Profile
            </CardTitle>
            <CardDescription>
              Student-declared skills (separate from verified session contributions).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
                Can Teach
              </p>
              {bundle.skills_offered.length === 0 ? (
                <p className="text-xs text-slate-500">No teaching skills listed.</p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {bundle.skills_offered.map((us) => (
                    <Badge key={us.id} variant="outline">
                      {us.skill?.name ?? "Skill"} · {us.proficiency} (Self-declared)
                    </Badge>
                  ))}
                </div>
              )}
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
                Learning Goals
              </p>
              {bundle.skills_wanted.length === 0 ? (
                <p className="text-xs text-slate-500">No learning skills listed.</p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {bundle.skills_wanted.map((us) => (
                    <Badge key={us.id} variant="outline">
                      {us.skill?.name ?? "Skill"} · {us.proficiency}
                    </Badge>
                  ))}
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <FolderGit2 className="h-4 w-4 text-navy-700" aria-hidden="true" />
              Projects, Certifications, Milestones & Challenges
            </CardTitle>
            <CardDescription>
              Unverified self-added credentials explicitly carry a self-reported status.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {bundle.items.length === 0 ? (
              <p className="text-sm text-slate-500">No portfolio entries added yet.</p>
            ) : (
              bundle.items.map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-slate-200 bg-white p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="outline">{ITEM_TYPE_LABELS[item.item_type]}</Badge>
                        <Badge variant={item.verification_status === "self_reported" ? "outline" : "default"}>
                          {item.verification_status === "self_reported"
                            ? "Self-reported"
                            : "Verified"}
                        </Badge>
                        {!item.is_public && (
                          <Badge variant="outline" className="text-amber-700 border-amber-300">
                            Private
                          </Badge>
                        )}
                      </div>
                      <h3 className="mt-1.5 font-semibold text-navy-900">{item.title}</h3>
                      {item.organization_or_issuer && (
                        <p className="text-xs text-slate-500">
                          Issuer / Context: {item.organization_or_issuer}
                        </p>
                      )}
                    </div>

                    {isOwner && (
                      <div className="flex items-center gap-1.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            toggleVisibilityMutation.mutate({
                              itemId: item.id,
                              nextPublic: !item.is_public,
                            })
                          }
                          aria-label={item.is_public ? "Make private" : "Make public"}
                        >
                          {item.is_public ? (
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : (
                            <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => deleteItemMutation.mutate(item.id)}
                          aria-label="Delete portfolio entry"
                        >
                          <Trash2 className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                        </Button>
                      </div>
                    )}
                  </div>

                  <p className="text-sm text-slate-700">{item.description}</p>

                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
                    {item.skill && <span>Skill: {item.skill.name}</span>}
                    {item.achieved_at && <span>Date: {item.achieved_at}</span>}
                    {item.external_url && (
                      <a
                        href={item.external_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-emerald-700 underline"
                      >
                        View Reference
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    )}
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Verified Teaching Contributions & Reviews */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <BookOpen className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Verified Teaching Contributions
            </CardTitle>
            <CardDescription>
              Completed sessions mutually confirmed by both mentor and learner.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {bundle.verified_contributions.length === 0 ? (
              <p className="text-sm text-slate-500">
                No completed teaching sessions recorded yet.
              </p>
            ) : (
              bundle.verified_contributions.map((contrib) => (
                <div
                  key={contrib.session_id}
                  className="rounded-lg border border-slate-200 px-3.5 py-2.5 text-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-navy-900">{contrib.title}</span>
                    <Badge variant="default">Verified</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    {contrib.skill_name ? `${contrib.skill_name} · ` : ""}
                    {contrib.duration_minutes} mins ·{" "}
                    {new Date(contrib.completed_at).toLocaleDateString()}
                    {contrib.learner_name ? ` · Learner: ${contrib.learner_name}` : ""}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Star className="h-4 w-4 text-amber-500" aria-hidden="true" />
              Verified Peer Reviews
            </CardTitle>
            <CardDescription>
              Multi-dimensional ratings from completed session participants.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {bundle.reviews.length === 0 ? (
              <p className="text-sm text-slate-500">
                No verified peer reviews received yet.
              </p>
            ) : (
              bundle.reviews.map((rev) => (
                <div
                  key={rev.id}
                  className="rounded-lg border border-slate-200 px-3.5 py-2.5 text-sm space-y-1.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-navy-900">
                      {rev.reviewer?.full_name ?? "Verified Peer"}
                    </span>
                    <span className="text-xs font-semibold text-amber-700">
                      Overall {rev.rating}/5
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs text-slate-600">
                    <span>Teaching: {rev.teaching_quality}/5</span>
                    <span>Communication: {rev.communication}/5</span>
                    <span>Reliability: {rev.reliability}/5</span>
                  </div>
                  {rev.comment && <p className="text-xs text-slate-700">{rev.comment}</p>}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <div className="flex justify-end">
        <Button variant="ghost" size="sm" onClick={() => void handleShareCopy(bundle.share_path)}>
          <Copy className="h-3.5 w-3.5" aria-hidden="true" />
          {bundle.share_path}
        </Button>
      </div>
    </div>
  );
}
