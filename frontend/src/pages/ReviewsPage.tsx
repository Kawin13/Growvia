import { useQuery } from "@tanstack/react-query";
import { MessageSquareQuote, Star } from "lucide-react";
import { Link } from "react-router-dom";

import { GROWTH_SUBNAV } from "@/app/layouts/navigation-config";
import { EmptyState, LoadingSkeleton } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
import { SectionSubnav } from "@/components/common/TabBar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth/auth-context";
import { apiClient } from "@/lib/api-client";
import type { PublicPortfolioBundle } from "@/types/api";

export function ReviewsPage() {
  const { user } = useAuth();

  const bundleQuery = useQuery({
    queryKey: ["portfolio", "bundle", user?.username],
    enabled: Boolean(user?.username),
    queryFn: async () => {
      const res = await apiClient.get<PublicPortfolioBundle>(`/portfolio/${user?.username}`);
      return res.data;
    },
  });

  const rep = bundleQuery.data?.reputation;
  const reviews = bundleQuery.data?.reviews ?? [];

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <PageHeader
        title="Reviews & Reputation"
        description="Verified multi-dimensional peer feedback unlocked strictly after completed learning sessions."
        breadcrumbs={[{ label: "My Growth", to: "/growth" }, { label: "Reviews & Reputation" }]}
        actions={
          <Button variant="outline" asChild>
            <Link to="/learning-sessions">Review Completed Sessions</Link>
          </Button>
        }
      />

      <SectionSubnav items={GROWTH_SUBNAV} ariaLabel="My Growth sections" />

      {bundleQuery.isLoading ? (
        <LoadingSkeleton rows={3} />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Overall Rating</CardDescription>
                <CardTitle className="text-2xl text-navy-900">
                  {rep?.average_overall_rating ? `${rep.average_overall_rating.toFixed(2)} / 5` : "No reviews yet"}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                {rep?.reviews_count ?? 0} verified reviews
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Teaching Clarity</CardDescription>
                <CardTitle className="text-2xl text-navy-900">
                  {rep?.average_teaching_quality ? `${rep.average_teaching_quality.toFixed(2)} / 5` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Communication</CardDescription>
                <CardTitle className="text-2xl text-navy-900">
                  {rep?.average_communication ? `${rep.average_communication.toFixed(2)} / 5` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Reliability</CardDescription>
                <CardTitle className="text-2xl text-navy-900">
                  {rep?.average_reliability ? `${rep.average_reliability.toFixed(2)} / 5` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg text-navy-900">
                <MessageSquareQuote className="h-5 w-5 text-emerald-700" aria-hidden="true" />
                Reviews Received ({reviews.length})
              </CardTitle>
              <CardDescription>
                Peer reviews from completed 1:1 sessions and mentoring exchanges.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {reviews.length === 0 ? (
                <EmptyState
                  icon={Star}
                  title="No peer reviews received yet"
                  description="Complete a mentoring or learning session to start building your verified reputation."
                  action={
                    <Button size="sm" asChild>
                      <Link to="/learning-sessions">Go to Sessions</Link>
                    </Button>
                  }
                />
              ) : (
                <div className="space-y-3">
                  {reviews.map((rev) => (
                    <div key={rev.id} className="rounded-xl border border-slate-200 p-4 space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="text-sm font-semibold text-navy-900">
                            {rev.reviewer?.full_name ?? "Verified Peer"} (@
                            {rev.reviewer?.username ?? "peer"})
                          </p>
                          <p className="text-xs text-slate-500">
                            {new Date(rev.created_at).toLocaleDateString()}
                          </p>
                        </div>
                        <Badge variant="default">{rev.rating} / 5 ★</Badge>
                      </div>
                      {rev.comment && <p className="text-sm text-slate-700">{rev.comment}</p>}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
