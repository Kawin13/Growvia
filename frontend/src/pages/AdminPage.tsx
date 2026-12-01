import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocation } from "react-router-dom";
import {
  AlertTriangle,
  Building2,
  Check,
  Coins,
  Flag,
  FolderKanban,
  Gavel,
  History,
  Plus,
  Search,
  ShieldAlert,
  Sparkles,
  Terminal,
  Users,
  X,
} from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  AdminOverviewResponse,
  AdminReportPublic,
  AdminStudentDetail,
  AdminStudentListItem,
  ChallengeCategory,
  ChallengeEvaluationType,
  ChallengeSubmissionPublic,
  CollegePublic,
  CollegeRequestPublic,
  CreditLedgerTransactionPublic,
  CreditPolicyPublic,
  ModerationHistoryEntry,
  PaginatedResponse,
  SessionDisputePublic,
  SkillCategoryPublic,
  SkillChallengeAdminPublic,
  SkillPublic,
} from "@/types/api";

export function AdminPage() {
  const queryClient = useQueryClient();
  const location = useLocation();
  const isModWorkspace = location.pathname.startsWith("/mod");

  const [catName, setCatName] = useState("");
  const [catDescription, setCatDescription] = useState("");
  const [catOrder, setCatOrder] = useState("15");

  const [skillName, setSkillName] = useState("");
  const [skillCategoryId, setSkillCategoryId] = useState("");
  const [skillDescription, setSkillDescription] = useState("");

  const [policyDuration, setPolicyDuration] = useState("30");
  const [policyTeachCredits, setPolicyTeachCredits] = useState("10");
  const [policyLearnCredits, setPolicyLearnCredits] = useState("10");
  const [policyStarterCredits, setPolicyStarterCredits] = useState("10");

  const [adjUserId, setAdjUserId] = useState("");
  const [adjDelta, setAdjDelta] = useState("10");
  const [adjReason, setAdjReason] = useState("");
  const [flaggedUnusualOnly, setFlaggedUnusualOnly] = useState(false);
  const [disputeNote, setDisputeNote] = useState<Record<string, string>>({});

  const [userSearch, setUserSearch] = useState("");
  const [userStatusFilter, setUserStatusFilter] = useState("all");
  const [selectedUserId, setSelectedUserId] = useState<string | null>(null);
  const [suspendReason, setSuspendReason] = useState("");

  const [reportStatusFilter, setReportStatusFilter] = useState("open");
  const [reportTypeFilter, setReportTypeFilter] = useState("all");
  const [reportNotes, setReportNotes] = useState<Record<string, string>>({});

  const [collegeSearch, setCollegeSearch] = useState("");
  const [mergeSourceId, setMergeSourceId] = useState("");
  const [mergeTargetId, setMergeTargetId] = useState("");
  const [mergeReason, setMergeReason] = useState("");

  const [chTitle, setChTitle] = useState("");
  const [chCategory, setChCategory] = useState<ChallengeCategory>("programming");
  const [chEvalType, setChEvalType] = useState<ChallengeEvaluationType>("objective");
  const [chInstructions, setChInstructions] = useState("");
  const [chAnswer, setChAnswer] = useState("");
  const [chReward, setChReward] = useState("5");
  const [subFeedback, setSubFeedback] = useState<Record<string, string>>({});
  const [subScore, setSubScore] = useState<Record<string, string>>({});

  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  const overviewQuery = useQuery({
    queryKey: ["admin", "overview"],
    queryFn: async () => {
      const res = await apiClient.get<AdminOverviewResponse>("/admin/overview");
      return res.data;
    },
  });

  const usersQuery = useQuery({
    queryKey: ["admin", "users", userSearch, userStatusFilter],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (userSearch.trim()) params.set("q", userSearch.trim());
      if (userStatusFilter !== "all") params.set("status", userStatusFilter);
      const qs = params.toString();
      const res = await apiClient.get<PaginatedResponse<AdminStudentListItem>>(
        `/admin/users${qs ? `?${qs}` : ""}`
      );
      return res.data;
    },
  });

  const selectedStudentQuery = useQuery({
    queryKey: ["admin", "user-detail", selectedUserId],
    enabled: Boolean(selectedUserId),
    queryFn: async () => {
      const res = await apiClient.get<AdminStudentDetail>(`/admin/users/${selectedUserId}`);
      return res.data;
    },
  });

  const reportsQuery = useQuery({
    queryKey: ["admin", "reports", reportStatusFilter, reportTypeFilter],
    queryFn: async () => {
      const params = new URLSearchParams();
      params.set("status", reportStatusFilter);
      if (reportTypeFilter !== "all") params.set("target_type", reportTypeFilter);
      const res = await apiClient.get<AdminReportPublic[]>(`/admin/reports?${params.toString()}`);
      return res.data;
    },
  });

  const historyQuery = useQuery({
    queryKey: ["admin", "moderation-history"],
    queryFn: async () => {
      const res = await apiClient.get<ModerationHistoryEntry[]>("/admin/moderation-history?limit=40");
      return res.data;
    },
  });

  const categoriesQuery = useQuery({
    queryKey: ["admin", "skill-categories"],
    queryFn: async () => {
      const res = await apiClient.get<SkillCategoryPublic[]>(
        "/admin/skill-categories?include_inactive=true"
      );
      return res.data;
    },
  });

  const skillsQuery = useQuery({
    queryKey: ["admin", "skills"],
    queryFn: async () => {
      const res = await apiClient.get<SkillPublic[]>("/admin/skills?include_inactive=true");
      return res.data;
    },
  });

  const collegeRequestsQuery = useQuery({
    queryKey: ["admin", "college-requests"],
    queryFn: async () => {
      const res = await apiClient.get<CollegeRequestPublic[]>("/colleges/requests/pending");
      return res.data;
    },
  });

  const collegesQuery = useQuery({
    queryKey: ["admin", "colleges", collegeSearch],
    queryFn: async () => {
      const qs = collegeSearch.trim() ? `?q=${encodeURIComponent(collegeSearch.trim())}` : "";
      const res = await apiClient.get<CollegePublic[]>(`/admin/colleges${qs}`);
      return res.data;
    },
  });

  const policyQuery = useQuery({
    queryKey: ["admin", "policy"],
    queryFn: async () => {
      const res = await apiClient.get<CreditPolicyPublic>("/admin/policy");
      setPolicyDuration(String(res.data.default_session_duration_minutes));
      setPolicyTeachCredits(String(res.data.teach_credits_per_session));
      setPolicyLearnCredits(String(res.data.learn_credits_per_session));
      setPolicyStarterCredits(String(res.data.starter_credits));
      return res.data;
    },
  });

  const disputesQuery = useQuery({
    queryKey: ["admin", "disputes"],
    queryFn: async () => {
      const res = await apiClient.get<SessionDisputePublic[]>("/admin/disputes?status=open");
      return res.data;
    },
  });

  const ledgerQuery = useQuery({
    queryKey: ["admin", "ledger", flaggedUnusualOnly],
    queryFn: async () => {
      const suffix = flaggedUnusualOnly ? "?flagged_unusual=true" : "";
      const res = await apiClient.get<PaginatedResponse<CreditLedgerTransactionPublic>>(
        `/admin/ledger${suffix}`
      );
      return res.data;
    },
  });

  const challengesAdminQuery = useQuery({
    queryKey: ["admin", "challenges"],
    queryFn: async () => {
      const res = await apiClient.get<SkillChallengeAdminPublic[]>("/admin/challenges");
      return res.data;
    },
  });

  const pendingSubmissionsQuery = useQuery({
    queryKey: ["admin", "challenge-submissions-pending"],
    queryFn: async () => {
      const res = await apiClient.get<ChallengeSubmissionPublic[]>(
        "/admin/challenges/submissions/pending"
      );
      return res.data;
    },
  });

  const createChallengeMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/admin/challenges", {
        title: chTitle.trim(),
        category: chCategory,
        difficulty: "beginner",
        instructions: chInstructions.trim(),
        evaluation_type: chEvalType,
        objective_answer: chEvalType === "objective" ? chAnswer.trim() : null,
        credit_reward: Number(chReward) || 5,
        status: "published",
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setActionSuccess("Skill challenge published.");
      setChTitle("");
      setChInstructions("");
      setChAnswer("");
      await queryClient.invalidateQueries({ queryKey: ["admin", "challenges"] });
      await queryClient.invalidateQueries({ queryKey: ["challenges"] });
    },
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Could not create challenge.");
    },
  });

  const reviewSubmissionMutation = useMutation({
    mutationFn: async ({
      submissionId,
      status,
    }: {
      submissionId: string;
      status: "passed" | "needs_revision";
    }) => {
      await apiClient.post(`/admin/challenges/submissions/${submissionId}/review`, {
        status,
        score: Number(subScore[submissionId] || (status === "passed" ? "90" : "50")),
        feedback: (subFeedback[submissionId] || "Reviewed by Growvia challenge moderator.").trim(),
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setActionSuccess("Challenge submission graded and eligible reward issued.");
      await queryClient.invalidateQueries({ queryKey: ["admin", "challenge-submissions-pending"] });
      await queryClient.invalidateQueries({ queryKey: ["admin", "challenges"] });
      await queryClient.invalidateQueries({ queryKey: ["admin", "ledger"] });
    },
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Could not grade submission.");
    },
  });

  const refreshGovernance = async () => {
    await queryClient.invalidateQueries({ queryKey: ["admin", "overview"] });
    await queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    await queryClient.invalidateQueries({ queryKey: ["admin", "user-detail"] });
    await queryClient.invalidateQueries({ queryKey: ["admin", "reports"] });
    await queryClient.invalidateQueries({ queryKey: ["admin", "moderation-history"] });
  };

  const suspendMutation = useMutation({
    mutationFn: async ({ userId, restore }: { userId: string; restore: boolean }) => {
      const path = restore
        ? `/admin/users/${userId}/restore`
        : `/admin/users/${userId}/suspend`;
      await apiClient.post(path, { reason: suspendReason.trim() });
    },
    onSuccess: async (_, vars) => {
      setActionError(null);
      setActionSuccess(
        vars.restore ? "Student account restored and recorded in audit log." : "Student account suspended."
      );
      setSuspendReason("");
      await refreshGovernance();
    },
    onError: (err) => {
      setActionSuccess(null);
      setActionError(err instanceof ApiClientError ? err.message : "Account action failed.");
    },
  });

  const resolveReportMutation = useMutation({
    mutationFn: async ({
      reportId,
      status,
      suspendUser,
    }: {
      reportId: string;
      status: "resolved" | "dismissed";
      suspendUser?: boolean;
    }) => {
      await apiClient.post(`/admin/reports/${reportId}/resolve`, {
        status,
        resolution_note: (reportNotes[reportId] || "Reviewed and processed by Growvia moderation.").trim(),
        suspend_target_user: Boolean(suspendUser),
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setActionSuccess("Moderation report resolved and logged.");
      await refreshGovernance();
    },
    onError: (err) => {
      setActionSuccess(null);
      setActionError(err instanceof ApiClientError ? err.message : "Could not resolve report.");
    },
  });

  const updatePolicyMutation = useMutation({
    mutationFn: async () => {
      await apiClient.patch("/admin/policy", {
        default_session_duration_minutes: Number(policyDuration),
        teach_credits_per_session: Number(policyTeachCredits),
        learn_credits_per_session: Number(policyLearnCredits),
        starter_credits: Number(policyStarterCredits),
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setActionSuccess("Credit policy updated.");
      await queryClient.invalidateQueries({ queryKey: ["admin", "policy"] });
      await queryClient.invalidateQueries({ queryKey: ["admin", "moderation-history"] });
      await queryClient.invalidateQueries({ queryKey: ["wallet"] });
    },
    onError: (err) => {
      setActionSuccess(null);
      setActionError(err instanceof ApiClientError ? err.message : "Failed to update policy.");
    },
  });

  const adjustWalletMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/admin/wallet/adjust", {
        user_id: adjUserId.trim(),
        delta: Number(adjDelta),
        reason: adjReason.trim(),
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setActionSuccess("Administrative credit adjustment recorded in ledger.");
      setAdjUserId("");
      setAdjReason("");
      await queryClient.invalidateQueries({ queryKey: ["admin", "ledger"] });
      await queryClient.invalidateQueries({ queryKey: ["admin", "moderation-history"] });
      await queryClient.invalidateQueries({ queryKey: ["wallet"] });
    },
    onError: (err) => {
      setActionSuccess(null);
      setActionError(err instanceof ApiClientError ? err.message : "Adjustment failed.");
    },
  });

  const resolveDisputeMutation = useMutation({
    mutationFn: async ({
      id,
      outcome,
    }: {
      id: string;
      outcome: "refund_learner" | "release_to_mentor" | "split" | "dismiss";
    }) => {
      await apiClient.post(`/admin/disputes/${id}/resolve`, {
        outcome,
        resolution_note: (disputeNote[id] || "Reviewed and resolved by moderation team.").trim(),
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setActionSuccess("Dispute resolved and ledger settled.");
      await queryClient.invalidateQueries({ queryKey: ["admin", "disputes"] });
      await queryClient.invalidateQueries({ queryKey: ["admin", "ledger"] });
      await refreshGovernance();
    },
    onError: (err) => {
      setActionSuccess(null);
      setActionError(err instanceof ApiClientError ? err.message : "Failed to resolve dispute.");
    },
  });

  const refreshCatalog = async () => {
    await queryClient.invalidateQueries({ queryKey: ["admin", "skill-categories"] });
    await queryClient.invalidateQueries({ queryKey: ["admin", "skills"] });
    await queryClient.invalidateQueries({ queryKey: ["skills"] });
  };

  const createCategoryMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/admin/skill-categories", {
        name: catName.trim(),
        description: catDescription.trim() || null,
        display_order: Number(catOrder) || 0,
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setCatName("");
      setCatDescription("");
      await refreshCatalog();
    },
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to create category.");
    },
  });

  const toggleCategoryMutation = useMutation({
    mutationFn: async ({ id, is_active }: { id: string; is_active: boolean }) => {
      await apiClient.patch(`/admin/skill-categories/${id}`, { is_active });
    },
    onSuccess: refreshCatalog,
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to update category.");
    },
  });

  const createSkillMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/admin/skills", {
        name: skillName.trim(),
        category_id: skillCategoryId,
        description: skillDescription.trim() || null,
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setSkillName("");
      setSkillDescription("");
      await refreshCatalog();
    },
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to create skill.");
    },
  });

  const toggleSkillMutation = useMutation({
    mutationFn: async ({ id, is_active }: { id: string; is_active: boolean }) => {
      await apiClient.patch(`/admin/skills/${id}`, { is_active });
    },
    onSuccess: refreshCatalog,
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to update skill.");
    },
  });

  const reviewCollegeMutation = useMutation({
    mutationFn: async ({ id, status }: { id: string; status: "approved" | "rejected" }) => {
      await apiClient.post(`/colleges/requests/${id}/review`, { status });
    },
    onSuccess: async () => {
      setActionError(null);
      await queryClient.invalidateQueries({ queryKey: ["admin", "college-requests"] });
      await queryClient.invalidateQueries({ queryKey: ["admin", "colleges"] });
      await queryClient.invalidateQueries({ queryKey: ["colleges"] });
      await refreshGovernance();
    },
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to review request.");
    },
  });

  const updateCollegeStatusMutation = useMutation({
    mutationFn: async ({
      id,
      verification_status,
    }: {
      id: string;
      verification_status: "verified" | "pending" | "rejected";
    }) => {
      await apiClient.patch(`/admin/colleges/${id}`, { verification_status });
    },
    onSuccess: async () => {
      setActionError(null);
      setActionSuccess("College verification status updated.");
      await queryClient.invalidateQueries({ queryKey: ["admin", "colleges"] });
      await queryClient.invalidateQueries({ queryKey: ["colleges"] });
      await refreshGovernance();
    },
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to update college.");
    },
  });

  const mergeCollegesMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/admin/colleges/merge", {
        source_college_id: mergeSourceId,
        target_college_id: mergeTargetId,
        reason: mergeReason.trim(),
      });
    },
    onSuccess: async () => {
      setActionError(null);
      setActionSuccess("Duplicate college merged cleanly and accounts reassigned.");
      setMergeSourceId("");
      setMergeTargetId("");
      setMergeReason("");
      await queryClient.invalidateQueries({ queryKey: ["admin", "colleges"] });
      await queryClient.invalidateQueries({ queryKey: ["colleges"] });
      await refreshGovernance();
    },
    onError: (err) => {
      setActionSuccess(null);
      setActionError(err instanceof ApiClientError ? err.message : "College merge failed.");
    },
  });

  const handleCreateCategory = (e: FormEvent) => {
    e.preventDefault();
    if (!catName.trim()) return;
    createCategoryMutation.mutate();
  };

  const handleCreateSkill = (e: FormEvent) => {
    e.preventDefault();
    if (!skillName.trim() || !skillCategoryId) return;
    createSkillMutation.mutate();
  };

  const ov = overviewQuery.data;

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900 text-emerald-400">
          <ShieldAlert className="h-5 w-5" aria-hidden="true" />
        </div>
        <div>
          <h1 className="font-display text-2xl font-extrabold text-navy-900">
            {isModWorkspace ? "Moderation Workspace" : "Moderation & Admin Console"}
          </h1>
          <p className="text-sm text-slate-600">
            {isModWorkspace
              ? "Review student reports, session disputes, content safety, and moderation audit history."
              : "Live database metrics, student governance, report moderation, credit auditing, and college management."}
          </p>
        </div>
      </div>

      {overviewQuery.error && (
        <Alert variant="destructive">
          {overviewQuery.error instanceof ApiClientError
            ? overviewQuery.error.message
            : "Failed to load admin overview."}
        </Alert>
      )}

      {actionError && <Alert variant="destructive">{actionError}</Alert>}
      {actionSuccess && <Alert variant="success">{actionSuccess}</Alert>}

      {/* Genuine DB-Derived Metrics */}
      {ov && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Total Registered Users</CardTitle>
              <CardDescription>Active: {ov.active_users ?? ov.total_users} · Suspended: {ov.suspended_users ?? 0}</CardDescription>
            </CardHeader>
            <CardContent>
              <p className="font-display text-3xl font-extrabold text-navy-900">
                {ov.total_users}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Verified Email Accounts</CardTitle>
              <CardDescription>Campus verified: {ov.college_verified_users ?? 0}</CardDescription>
            </CardHeader>
            <CardContent>
              <p className="font-display text-3xl font-extrabold text-emerald-700">
                {ov.email_verified_users}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Sessions & Requests</CardTitle>
              <CardDescription>Pending Quick Help / Learning requests</CardDescription>
            </CardHeader>
            <CardContent className="space-y-1">
              <p className="font-display text-2xl font-extrabold text-navy-900">
                {ov.completed_sessions_count ?? 0}{" "}
                <span className="text-xs font-medium text-slate-500">completed sessions</span>
              </p>
              <p className="text-xs text-slate-600">
                {ov.pending_requests_count ?? 0} pending requests
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Safety & Credit Ledger</CardTitle>
              <CardDescription>
                {ov.open_disputes_count ?? 0} open disputes · {ov.open_reports_count ?? 0} open reports
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-1">
              <p className="font-display text-2xl font-extrabold text-navy-900">
                {ov.total_credit_transactions ?? 0}{" "}
                <span className="text-xs font-medium text-slate-500">ledger entries</span>
              </p>
              <p className="text-xs text-slate-600">
                {ov.total_credits_circulated ?? 0} credits transacted
              </p>
            </CardContent>
          </Card>
        </div>
      )}

      {/* User Governance & Suspension */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Users className="h-5 w-5 text-emerald-600" aria-hidden="true" />
            Student Governance ({usersQuery.data?.total ?? 0})
          </CardTitle>
          <CardDescription>
            Search registered students, inspect verification status and report counts, and suspend or
            restore accounts with audit reasons.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <div className="relative flex-1 min-w-[220px]">
              <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" aria-hidden="true" />
              <Input
                value={userSearch}
                onChange={(e) => setUserSearch(e.target.value)}
                placeholder="Search by name, @username, email, or college..."
                className="pl-9"
              />
            </div>
            <select
              value={userStatusFilter}
              onChange={(e) => setUserStatusFilter(e.target.value)}
              aria-label="Filter student accounts"
              className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="all">All Accounts</option>
              <option value="active">Active</option>
              <option value="suspended">Suspended</option>
              <option value="verified">Email Verified</option>
            </select>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-2 max-h-72 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200">
              {(usersQuery.data?.items ?? []).map((u) => (
                <div
                  key={u.id}
                  className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-navy-900 truncate">{u.full_name}</span>
                      <Badge
                        variant="outline"
                        className={u.is_suspended ? "border-rose-300 text-rose-700" : undefined}
                      >
                        {u.is_suspended ? "Suspended" : u.role}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-500 truncate">
                      @{u.username} · {u.email}
                      {u.college_name ? ` · ${u.college_name}` : ""}
                    </p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant={selectedUserId === u.id ? "navy" : "outline"}
                    onClick={() => setSelectedUserId(u.id)}
                  >
                    Inspect
                  </Button>
                </div>
              ))}
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3 text-xs">
              {!selectedStudentQuery.data ? (
                <p className="text-slate-500">
                  Select a student on the left to review verification flags, sessions, reports, and
                  account actions.
                </p>
              ) : (
                <>
                  <div>
                    <p className="text-sm font-bold text-navy-900">
                      {selectedStudentQuery.data.full_name}
                    </p>
                    <p className="text-slate-600">
                      @{selectedStudentQuery.data.username} · {selectedStudentQuery.data.email}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <Badge variant={selectedStudentQuery.data.email_verified ? "default" : "outline"}>
                      Email {selectedStudentQuery.data.email_verified ? "Verified" : "Unverified"}
                    </Badge>
                    <Badge variant={selectedStudentQuery.data.college_verified ? "default" : "outline"}>
                      Campus {selectedStudentQuery.data.college_verified ? "Verified" : "Unverified"}
                    </Badge>
                    <Badge variant="outline">
                      Reports: {selectedStudentQuery.data.reports_against_count}
                    </Badge>
                  </div>
                  <p className="text-slate-600">
                    Sessions completed: {selectedStudentQuery.data.completed_sessions_count} ·
                    Credits: {selectedStudentQuery.data.credit_balance}
                  </p>
                  <Input
                    value={suspendReason}
                    onChange={(e) => setSuspendReason(e.target.value)}
                    placeholder="Mandatory audit reason (min 5 chars)..."
                  />
                  <Button
                    type="button"
                    size="sm"
                    variant={selectedStudentQuery.data.is_suspended ? "navy" : "destructive"}
                    disabled={suspendReason.trim().length < 5 || suspendMutation.isPending}
                    onClick={() =>
                      suspendMutation.mutate({
                        userId: selectedStudentQuery.data!.id,
                        restore: selectedStudentQuery.data!.is_suspended,
                      })
                    }
                  >
                    {selectedStudentQuery.data.is_suspended
                      ? "Restore Account"
                      : "Suspend Account"}
                  </Button>
                </>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Moderation Queue & Immutable Audit History */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Flag className="h-5 w-5 text-amber-600" aria-hidden="true" />
              Moderation Reports Queue ({reportsQuery.data?.length ?? 0})
            </CardTitle>
            <CardDescription>
              Review content, user, and message reports with resolution notes.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex gap-2">
              <select
                value={reportStatusFilter}
                onChange={(e) => setReportStatusFilter(e.target.value)}
                aria-label="Filter report status"
                className="h-9 rounded-lg border border-slate-300 bg-white px-2.5 text-xs"
              >
                <option value="open">Open</option>
                <option value="resolved">Resolved</option>
                <option value="dismissed">Dismissed</option>
                <option value="all">All</option>
              </select>
              <select
                value={reportTypeFilter}
                onChange={(e) => setReportTypeFilter(e.target.value)}
                aria-label="Filter report type"
                className="h-9 rounded-lg border border-slate-300 bg-white px-2.5 text-xs"
              >
                <option value="all">All Targets</option>
                <option value="content">Content (Requests)</option>
                <option value="user">User Reports</option>
                <option value="message">Message Reports</option>
              </select>
            </div>

            {!reportsQuery.data || reportsQuery.data.length === 0 ? (
              <p className="text-sm text-slate-500">No moderation reports match this filter.</p>
            ) : (
              <div className="max-h-96 overflow-y-auto space-y-3">
                {reportsQuery.data.map((rep) => (
                  <div
                    key={rep.id}
                    className="rounded-xl border border-slate-200 p-3.5 space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant="outline" className="uppercase">
                        {rep.target_type.replace("_", " ")}
                      </Badge>
                      <Badge
                        variant={rep.status === "open" ? "outline" : "default"}
                        className={rep.status === "open" ? "border-rose-300 text-rose-700" : undefined}
                      >
                        {rep.status}
                      </Badge>
                    </div>
                    <p className="font-semibold text-navy-900">
                      {rep.target_summary || `Target ${rep.target_id}`}
                    </p>
                    <p className="text-slate-700">
                      Reason: <strong>{rep.reason}</strong>
                      {rep.details ? ` — ${rep.details}` : ""}
                    </p>
                    <p className="text-slate-500">
                      Reported by {rep.reporter?.full_name ?? "Student"}
                      {rep.target_owner ? ` · Target owner: @${rep.target_owner.username}` : ""}
                    </p>
                    {rep.status === "open" ? (
                      <>
                        <Input
                          value={reportNotes[rep.id] || ""}
                          onChange={(e) =>
                            setReportNotes((prev) => ({ ...prev, [rep.id]: e.target.value }))
                          }
                          placeholder="Resolution note..."
                        />
                        <div className="flex flex-wrap gap-1.5">
                          <Button
                            type="button"
                            size="sm"
                            variant="navy"
                            onClick={() =>
                              resolveReportMutation.mutate({
                                reportId: rep.id,
                                status: "resolved",
                              })
                            }
                          >
                            Resolve
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="destructive"
                            onClick={() =>
                              resolveReportMutation.mutate({
                                reportId: rep.id,
                                status: "resolved",
                                suspendUser: true,
                              })
                            }
                          >
                            Resolve & Suspend
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              resolveReportMutation.mutate({
                                reportId: rep.id,
                                status: "dismissed",
                              })
                            }
                          >
                            Dismiss
                          </Button>
                        </div>
                      </>
                    ) : (
                      rep.resolution_note && (
                        <p className="text-emerald-800">Resolution: {rep.resolution_note}</p>
                      )
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <History className="h-5 w-5 text-navy-700" aria-hidden="true" />
              Moderation & Audit History
            </CardTitle>
            <CardDescription>
              Immutable database log of suspensions, report rulings, credit edits, and college updates.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!historyQuery.data || historyQuery.data.length === 0 ? (
              <p className="text-sm text-slate-500">No moderation history entries recorded yet.</p>
            ) : (
              <div className="max-h-96 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200">
                {historyQuery.data.map((entry) => (
                  <div key={entry.id} className="px-3.5 py-2.5 text-xs space-y-0.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-navy-900">
                        {entry.entity_type.replace("_", " ")} · {entry.action}
                      </span>
                      <span className="text-slate-400">
                        {new Date(entry.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="text-slate-600">
                      Actor: {entry.actor?.full_name ?? "System / Admin"}
                      {entry.from_status || entry.to_status
                        ? ` (${entry.from_status ?? "-"} -> ${entry.to_status ?? "-"})`
                        : ""}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Skill Catalogue Management */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FolderKanban className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              Skill Categories ({categoriesQuery.data?.length ?? 0})
            </CardTitle>
            <CardDescription>
              Create or toggle active skill categories exposed to onboarding and discovery filters.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <form
              onSubmit={handleCreateCategory}
              className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4"
            >
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="space-y-1 sm:col-span-2">
                  <Label htmlFor="admin-cat-name">Category Name</Label>
                  <Input
                    id="admin-cat-name"
                    value={catName}
                    onChange={(e) => setCatName(e.target.value)}
                    placeholder="e.g. Robotics & Drones"
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="admin-cat-order">Order</Label>
                  <Input
                    id="admin-cat-order"
                    type="number"
                    min={0}
                    max={999}
                    value={catOrder}
                    onChange={(e) => setCatOrder(e.target.value)}
                  />
                </div>
              </div>
              <div className="space-y-1">
                <Label htmlFor="admin-cat-desc">Description (optional)</Label>
                <Input
                  id="admin-cat-desc"
                  value={catDescription}
                  onChange={(e) => setCatDescription(e.target.value)}
                  placeholder="Short description shown to moderators"
                />
              </div>
              <Button
                type="submit"
                size="sm"
                variant="navy"
                disabled={createCategoryMutation.isPending || !catName.trim()}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add Category
              </Button>
            </form>

            <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200">
              {categoriesQuery.data?.map((cat) => (
                <div key={cat.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
                  <div className="min-w-0">
                    <p className="font-medium text-navy-900 truncate">{cat.name}</p>
                    <p className="text-xs text-slate-500">
                      slug: {cat.slug} · order {cat.display_order}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Badge variant={cat.is_active ? "default" : "outline"}>
                      {cat.is_active ? "Active" : "Inactive"}
                    </Badge>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        toggleCategoryMutation.mutate({ id: cat.id, is_active: !cat.is_active })
                      }
                    >
                      {cat.is_active ? "Disable" : "Enable"}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              Skills Catalogue ({skillsQuery.data?.length ?? 0})
            </CardTitle>
            <CardDescription>
              Add new skills under any category or toggle availability without redeploying code.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <form
              onSubmit={handleCreateSkill}
              className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4"
            >
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="admin-skill-name">Skill Name</Label>
                  <Input
                    id="admin-skill-name"
                    value={skillName}
                    onChange={(e) => setSkillName(e.target.value)}
                    placeholder="e.g. Prompt Engineering"
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="admin-skill-category">Category</Label>
                  <select
                    id="admin-skill-category"
                    value={skillCategoryId}
                    onChange={(e) => setSkillCategoryId(e.target.value)}
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                    required
                  >
                    <option value="">Select category...</option>
                    {categoriesQuery.data?.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {cat.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="space-y-1">
                <Label htmlFor="admin-skill-desc">Description (optional)</Label>
                <Input
                  id="admin-skill-desc"
                  value={skillDescription}
                  onChange={(e) => setSkillDescription(e.target.value)}
                  placeholder="Canonical skill summary"
                />
              </div>
              <Button
                type="submit"
                size="sm"
                variant="navy"
                disabled={createSkillMutation.isPending || !skillName.trim() || !skillCategoryId}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add Skill
              </Button>
            </form>

            <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200">
              {skillsQuery.data?.map((skill) => (
                <div key={skill.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
                  <div className="min-w-0">
                    <p className="font-medium text-navy-900 truncate">{skill.name}</p>
                    <p className="text-xs text-slate-500">category: {skill.category}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Badge variant={skill.is_active !== false ? "default" : "outline"}>
                      {skill.is_active !== false ? "Active" : "Disabled"}
                    </Badge>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        toggleSkillMutation.mutate({
                          id: skill.id,
                          is_active: skill.is_active === false,
                        })
                      }
                    >
                      {skill.is_active !== false ? "Disable" : "Enable"}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Credit Policy, Disputes & Platform Ledger */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Coins className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              Credit Policy & Manual Adjustment
            </CardTitle>
            <CardDescription>
              Configure MVP credit amounts/durations and record auditable adjustments.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {policyQuery.data && (
              <form
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  updatePolicyMutation.mutate();
                }}
                className="grid gap-3 sm:grid-cols-2 rounded-xl border border-slate-200 bg-slate-50/70 p-4"
              >
                <div className="space-y-1">
                  <Label htmlFor="pol-dur">Session Duration (min)</Label>
                  <Input
                    id="pol-dur"
                    type="number"
                    min={15}
                    max={240}
                    value={policyDuration}
                    onChange={(e) => setPolicyDuration(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="pol-starter">Starter Credits</Label>
                  <Input
                    id="pol-starter"
                    type="number"
                    min={0}
                    max={500}
                    value={policyStarterCredits}
                    onChange={(e) => setPolicyStarterCredits(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="pol-teach">Teach Credits Earned</Label>
                  <Input
                    id="pol-teach"
                    type="number"
                    min={1}
                    max={500}
                    value={policyTeachCredits}
                    onChange={(e) => setPolicyTeachCredits(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="pol-learn">Learn Credits Spent</Label>
                  <Input
                    id="pol-learn"
                    type="number"
                    min={1}
                    max={500}
                    value={policyLearnCredits}
                    onChange={(e) => setPolicyLearnCredits(e.target.value)}
                  />
                </div>
                <div className="sm:col-span-2">
                  <Button type="submit" size="sm" variant="navy" disabled={updatePolicyMutation.isPending}>
                    Save Policy Settings
                  </Button>
                </div>
              </form>
            )}

            <form
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                if (!adjUserId.trim() || adjReason.trim().length < 5) return;
                adjustWalletMutation.mutate();
              }}
              className="space-y-3 rounded-xl border border-slate-200 p-4"
            >
              <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
                Auditable Credit Adjustment
              </p>
              <div className="grid gap-3 sm:grid-cols-3">
                <Input
                  value={adjUserId}
                  onChange={(e) => setAdjUserId(e.target.value)}
                  placeholder="Student UUID"
                  className="sm:col-span-2"
                />
                <Input
                  type="number"
                  value={adjDelta}
                  onChange={(e) => setAdjDelta(e.target.value)}
                  placeholder="+10 or -5"
                />
              </div>
              <Input
                value={adjReason}
                onChange={(e) => setAdjReason(e.target.value)}
                placeholder="Required audit reason (min 5 chars)"
              />
              <Button
                type="submit"
                size="sm"
                variant="outline"
                disabled={adjustWalletMutation.isPending || !adjUserId.trim() || adjReason.trim().length < 5}
              >
                Apply Adjustment
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2">
                <Gavel className="h-5 w-5 text-amber-600" aria-hidden="true" />
                Open Session Disputes ({disputesQuery.data?.length ?? 0}) & Recent Ledger
              </CardTitle>
              <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={flaggedUnusualOnly}
                  onChange={(e) => setFlaggedUnusualOnly(e.target.checked)}
                />
                <AlertTriangle className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                Unusual Activity Only
              </label>
            </div>
            <CardDescription>
              Freeze settlement, inspect disputes, and review double-entry ledger records.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!disputesQuery.data || disputesQuery.data.length === 0 ? (
              <p className="text-sm text-slate-500">No open session disputes.</p>
            ) : (
              <div className="space-y-3">
                {disputesQuery.data.map((d) => (
                  <div
                    key={d.id}
                    className="rounded-xl border border-amber-200 bg-amber-50/40 p-3 space-y-2 text-xs"
                  >
                    <p className="font-semibold text-navy-900">
                      Opened by {d.opener?.full_name ?? "Student"} vs{" "}
                      {d.against_user?.full_name ?? "Peer"}
                    </p>
                    <p className="text-slate-700">{d.reason}</p>
                    <Input
                      value={disputeNote[d.id] || ""}
                      onChange={(e) =>
                        setDisputeNote((prev) => ({ ...prev, [d.id]: e.target.value }))
                      }
                      placeholder="Resolution audit note..."
                    />
                    <div className="flex flex-wrap gap-1.5">
                      <Button
                        type="button"
                        size="sm"
                        variant="navy"
                        onClick={() =>
                          resolveDisputeMutation.mutate({ id: d.id, outcome: "refund_learner" })
                        }
                      >
                        Refund Learner
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          resolveDisputeMutation.mutate({ id: d.id, outcome: "release_to_mentor" })
                        }
                      >
                        Release to Mentor
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          resolveDisputeMutation.mutate({ id: d.id, outcome: "split" })
                        }
                      >
                        Split 50/50
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="max-h-56 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200">
              {ledgerQuery.data?.items.slice(0, 15).map((tx) => (
                <div key={tx.id} className="flex items-center justify-between px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <p className="font-medium text-navy-900 truncate">
                      {tx.transaction_type.replace(/_/g, " ")} ({tx.status})
                    </p>
                    <p className="text-slate-500 truncate">{tx.description}</p>
                  </div>
                  <span className="font-semibold text-navy-900 shrink-0 ml-2">
                    {tx.balance_delta > 0 ? `+${tx.balance_delta}` : tx.amount}
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* College Governance: Requests, Verification Status & Duplicate Merging */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Pending College Requests ({collegeRequestsQuery.data?.length ?? 0})</CardTitle>
            <CardDescription>
              Review manual student submissions to verify and add colleges across India.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!collegeRequestsQuery.data || collegeRequestsQuery.data.length === 0 ? (
              <p className="text-sm text-slate-500">No pending college requests right now.</p>
            ) : (
              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {collegeRequestsQuery.data.map((req) => (
                  <div
                    key={req.id}
                    className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div>
                      <p className="font-semibold text-navy-900">{req.college_name}</p>
                      <p className="text-xs text-slate-600">
                        {req.city}, {req.state} · {req.institution_type}
                        {req.official_website ? ` · ${req.official_website}` : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="navy"
                        onClick={() =>
                          reviewCollegeMutation.mutate({ id: req.id, status: "approved" })
                        }
                      >
                        <Check className="h-3.5 w-3.5" aria-hidden="true" />
                        Approve
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          reviewCollegeMutation.mutate({ id: req.id, status: "rejected" })
                        }
                      >
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                        Reject
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Building2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              College Verification & Duplicate Merge
            </CardTitle>
            <CardDescription>
              Toggle college verification status or merge duplicate institutions into a verified canonical entry.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Input
              value={collegeSearch}
              onChange={(e) => setCollegeSearch(e.target.value)}
              placeholder="Search colleges by name, city, or state..."
            />

            <div className="max-h-52 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200">
              {(collegesQuery.data ?? []).map((col) => (
                <div key={col.id} className="flex items-center justify-between gap-2 px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <p className="font-semibold text-navy-900 truncate">{col.name}</p>
                    <p className="text-slate-500">
                      {col.city}, {col.state} · {col.verification_status}
                    </p>
                  </div>
                  <div className="flex gap-1 shrink-0">
                    {col.verification_status !== "verified" && (
                      <Button
                        type="button"
                        size="sm"
                        variant="navy"
                        onClick={() =>
                          updateCollegeStatusMutation.mutate({
                            id: col.id,
                            verification_status: "verified",
                          })
                        }
                      >
                        Verify
                      </Button>
                    )}
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        if (!mergeSourceId) {
                          setMergeSourceId(col.id);
                        } else if (mergeSourceId !== col.id) {
                          setMergeTargetId(col.id);
                        }
                      }}
                    >
                      {mergeSourceId === col.id
                        ? "Source"
                        : mergeTargetId === col.id
                          ? "Target"
                          : "Select"}
                    </Button>
                  </div>
                </div>
              ))}
            </div>

            <form
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                if (!mergeSourceId || !mergeTargetId || mergeReason.trim().length < 5) return;
                mergeCollegesMutation.mutate();
              }}
              className="space-y-2 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs"
            >
              <p className="font-semibold text-navy-900">Merge Duplicate College</p>
              <p className="text-slate-500">
                Duplicate (remove): {mergeSourceId || "Select above"} · Canonical (keep):{" "}
                {mergeTargetId || "Select above"}
              </p>
              <Input
                value={mergeReason}
                onChange={(e) => setMergeReason(e.target.value)}
                placeholder="Reason for merging duplicate college (min 5 chars)..."
              />
              <Button
                type="submit"
                size="sm"
                variant="navy"
                disabled={
                  !mergeSourceId ||
                  !mergeTargetId ||
                  mergeReason.trim().length < 5 ||
                  mergeCollegesMutation.isPending
                }
              >
                Merge Duplicate Into Canonical
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Daily Skill Challenges & Subjective Submission Reviews */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Terminal className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              Skill Challenges ({challengesAdminQuery.data?.length ?? 0})
            </CardTitle>
            <CardDescription>
              Create objective or subjective challenges across Programming, SQL, Aptitude, UI/UX, and
              AI/Data Science.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                if (!chTitle.trim() || chInstructions.trim().length < 10) return;
                createChallengeMutation.mutate();
              }}
              className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-xs"
            >
              <Input
                value={chTitle}
                onChange={(e) => setChTitle(e.target.value)}
                placeholder="Challenge Title (e.g. SQL Join Optimization)"
                required
              />
              <div className="grid gap-2 sm:grid-cols-3">
                <select
                  value={chCategory}
                  onChange={(e) => setChCategory(e.target.value as ChallengeCategory)}
                  className="h-9 rounded-lg border border-slate-300 bg-white px-2 text-xs"
                >
                  <option value="programming">Programming</option>
                  <option value="sql">SQL</option>
                  <option value="aptitude">Aptitude</option>
                  <option value="communication">Communication</option>
                  <option value="ui_ux">UI/UX</option>
                  <option value="ai_data_science">AI & Data Science</option>
                  <option value="problem_solving">Problem Solving</option>
                </select>
                <select
                  value={chEvalType}
                  onChange={(e) => setChEvalType(e.target.value as ChallengeEvaluationType)}
                  className="h-9 rounded-lg border border-slate-300 bg-white px-2 text-xs"
                >
                  <option value="objective">Objective (Auto)</option>
                  <option value="subjective">Subjective (Review)</option>
                </select>
                <Input
                  type="number"
                  min={0}
                  max={50}
                  value={chReward}
                  onChange={(e) => setChReward(e.target.value)}
                  placeholder="Reward"
                />
              </div>
              <textarea
                rows={2}
                value={chInstructions}
                onChange={(e) => setChInstructions(e.target.value)}
                placeholder="Challenge instructions..."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
                required
              />
              {chEvalType === "objective" && (
                <Input
                  value={chAnswer}
                  onChange={(e) => setChAnswer(e.target.value)}
                  placeholder="Expected objective answer key..."
                  required
                />
              )}
              <Button type="submit" size="sm" variant="navy" disabled={createChallengeMutation.isPending}>
                Publish Skill Challenge
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>
              Subjective Challenge Reviews ({pendingSubmissionsQuery.data?.length ?? 0})
            </CardTitle>
            <CardDescription>
              Evaluate student answers/attachments and award ledger credits on pass.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {!pendingSubmissionsQuery.data || pendingSubmissionsQuery.data.length === 0 ? (
              <p className="text-sm text-slate-500">No subjective submissions pending review.</p>
            ) : (
              pendingSubmissionsQuery.data.map((sub) => (
                <div key={sub.id} className="rounded-xl border border-slate-200 p-3 space-y-2 text-xs">
                  <p className="font-semibold text-navy-900">
                    {sub.challenge_title ?? "Skill Challenge"} ·{" "}
                    {sub.student?.full_name ?? "Student"}
                  </p>
                  {sub.answer_text && <p className="text-slate-700">{sub.answer_text}</p>}
                  {sub.attachment_url && (
                    <a
                      href={sub.attachment_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-emerald-700 underline"
                    >
                      View Attachment
                    </a>
                  )}
                  <div className="grid gap-2 sm:grid-cols-3">
                    <Input
                      type="number"
                      min={0}
                      max={100}
                      value={subScore[sub.id] || "90"}
                      onChange={(e) =>
                        setSubScore((prev) => ({ ...prev, [sub.id]: e.target.value }))
                      }
                      placeholder="Score"
                    />
                    <Input
                      value={subFeedback[sub.id] || ""}
                      onChange={(e) =>
                        setSubFeedback((prev) => ({ ...prev, [sub.id]: e.target.value }))
                      }
                      placeholder="Reviewer feedback..."
                      className="sm:col-span-2"
                    />
                  </div>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="navy"
                      onClick={() =>
                        reviewSubmissionMutation.mutate({ submissionId: sub.id, status: "passed" })
                      }
                    >
                      Pass & Credit
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        reviewSubmissionMutation.mutate({
                          submissionId: sub.id,
                          status: "needs_revision",
                        })
                      }
                    >
                      Needs Revision
                    </Button>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
