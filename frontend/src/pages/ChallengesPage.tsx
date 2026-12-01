import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Award, CheckCircle2, Clock, Sparkles, Terminal } from "lucide-react";

import { GROWTH_SUBNAV } from "@/app/layouts/navigation-config";
import { SectionSubnav } from "@/components/common/TabBar";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type { ChallengeCategory, SkillChallengePublic } from "@/types/api";

const CATEGORY_LABELS: Record<ChallengeCategory, string> = {
  programming: "Programming",
  sql: "SQL",
  aptitude: "Aptitude",
  communication: "Communication",
  ui_ux: "UI/UX",
  ai_data_science: "AI & Data Science",
  problem_solving: "Problem Solving",
};

export function ChallengesPage() {
  const queryClient = useQueryClient();
  const [category, setCategory] = useState<string>("all");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [attachments, setAttachments] = useState<Record<string, string>>({});
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const challengesQuery = useQuery({
    queryKey: ["challenges", category],
    queryFn: async () => {
      const qs = category !== "all" ? `?category=${encodeURIComponent(category)}` : "";
      const res = await apiClient.get<SkillChallengePublic[]>(`/challenges${qs}`);
      return res.data;
    },
  });

  const submitMutation = useMutation({
    mutationFn: async (challengeId: string) => {
      const res = await apiClient.post(`/challenges/${challengeId}/submit`, {
        answer_text: answers[challengeId]?.trim() || null,
        attachment_url: attachments[challengeId]?.trim() || null,
      });
      return res.data;
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setSuccessMsg("Challenge submission recorded! Eligible credits update automatically.");
      await queryClient.invalidateQueries({ queryKey: ["challenges"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard", "daily"] });
      await queryClient.invalidateQueries({ queryKey: ["wallet"] });
    },
    onError: (err) => {
      setSuccessMsg(null);
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Could not submit challenge response."
      );
    },
  });

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 border border-emerald-200 mb-2">
            <Terminal className="h-3.5 w-3.5" aria-hidden="true" />
            Optional Daily Skill Practice
          </div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Skill Challenges
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Practice real concepts at your own pace — no forced streaks and no penalties for taking
            breaks. Credits are awarded strictly for verified solutions.
          </p>
        </div>

        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          aria-label="Filter challenges by category"
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
        >
          <option value="all">All Categories</option>
          {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </div>

      <SectionSubnav items={GROWTH_SUBNAV} ariaLabel="My Growth sections" />

      {errorMsg && <Alert variant="destructive">{errorMsg}</Alert>}
      {successMsg && <Alert variant="success">{successMsg}</Alert>}

      {challengesQuery.isLoading ? (
        <p className="text-sm text-slate-600">Loading available skill challenges...</p>
      ) : !challengesQuery.data || challengesQuery.data.length === 0 ? (
        <Card>
          <CardContent className="p-8 text-center text-sm text-slate-500">
            No published skill challenges match this category right now.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {challengesQuery.data.map((ch) => {
            const sub = ch.my_submission;
            return (
              <Card key={ch.id}>
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2 mb-1.5">
                        <Badge variant="outline">{CATEGORY_LABELS[ch.category]}</Badge>
                        <Badge variant="muted" className="capitalize">
                          {ch.difficulty}
                        </Badge>
                        <Badge variant="outline" className="capitalize">
                          {ch.evaluation_type === "objective" ? "Auto-verified" : "Reviewer graded"}
                        </Badge>
                      </div>
                      <CardTitle className="text-lg">{ch.title}</CardTitle>
                    </div>
                    <Badge variant="default" className="gap-1">
                      <Award className="h-3.5 w-3.5" aria-hidden="true" />
                      +{ch.credit_reward} credits on pass
                    </Badge>
                  </div>
                  <CardDescription className="whitespace-pre-wrap text-slate-700 pt-1">
                    {ch.instructions}
                  </CardDescription>
                </CardHeader>

                <CardContent className="space-y-3">
                  {sub ? (
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-sm space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 font-semibold text-navy-900">
                          {sub.status === "passed" ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                          ) : (
                            <Clock className="h-4 w-4 text-amber-600" aria-hidden="true" />
                          )}
                          Submission Status: {sub.status.replace("_", " ")}
                        </span>
                        {sub.credits_awarded > 0 && (
                          <Badge variant="default">+{sub.credits_awarded} credits credited</Badge>
                        )}
                      </div>
                      {sub.score !== null && (
                        <p className="text-xs text-slate-600">Score: {sub.score} / 100</p>
                      )}
                      {sub.reviewer_feedback && (
                        <p className="text-xs text-slate-700">{sub.reviewer_feedback}</p>
                      )}
                    </div>
                  ) : (
                    <form
                      onSubmit={(e: FormEvent) => {
                        e.preventDefault();
                        submitMutation.mutate(ch.id);
                      }}
                      className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4"
                    >
                      {ch.objective_options && ch.objective_options.length > 0 ? (
                        <div className="space-y-1.5">
                          <Label>Choose an answer</Label>
                          <div className="grid gap-2 sm:grid-cols-2">
                            {ch.objective_options.map((opt) => (
                              <label
                                key={opt}
                                className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm cursor-pointer"
                              >
                                <input
                                  type="radio"
                                  name={`opt-${ch.id}`}
                                  value={opt}
                                  checked={answers[ch.id] === opt}
                                  onChange={() =>
                                    setAnswers((prev) => ({ ...prev, [ch.id]: opt }))
                                  }
                                />
                                <span>{opt}</span>
                              </label>
                            ))}
                          </div>
                        </div>
                      ) : (
                        <div className="space-y-1.5">
                          <Label htmlFor={`ans-${ch.id}`}>Your Solution / Answer</Label>
                          <textarea
                            id={`ans-${ch.id}`}
                            rows={3}
                            value={answers[ch.id] || ""}
                            onChange={(e) =>
                              setAnswers((prev) => ({ ...prev, [ch.id]: e.target.value }))
                            }
                            placeholder="Write your query, code snippet, or explanation..."
                            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                          />
                        </div>
                      )}

                      {ch.evaluation_type === "subjective" && (
                        <div className="space-y-1.5">
                          <Label htmlFor={`att-${ch.id}`}>Attachment / Repo / Figma URL (optional)</Label>
                          <Input
                            id={`att-${ch.id}`}
                            type="url"
                            value={attachments[ch.id] || ""}
                            onChange={(e) =>
                              setAttachments((prev) => ({ ...prev, [ch.id]: e.target.value }))
                            }
                            placeholder="https://github.com/... or https://figma.com/..."
                          />
                        </div>
                      )}

                      <Button
                        type="submit"
                        size="sm"
                        variant="navy"
                        disabled={
                          submitMutation.isPending ||
                          (!answers[ch.id]?.trim() && !attachments[ch.id]?.trim())
                        }
                      >
                        <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                        Submit Solution
                      </Button>
                    </form>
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
