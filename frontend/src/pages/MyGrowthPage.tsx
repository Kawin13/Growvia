import { useQuery } from "@tanstack/react-query";
import { Award, Coins, Star, Terminal, TrendingUp, UserPen } from "lucide-react";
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
import type { CreditWalletPublic, PublicPortfolioBundle } from "@/types/api";

export function MyGrowthPage() {
  const { user } = useAuth();

  const walletQuery = useQuery({
    queryKey: ["wallet", "me"],
    enabled: Boolean(user),
    queryFn: async () => {
      const res = await apiClient.get<CreditWalletPublic>("/wallet/me");
      return res.data;
    },
  });

  const portfolioQuery = useQuery({
    queryKey: ["portfolio", "bundle", user?.username],
    enabled: Boolean(user?.username),
    queryFn: async () => {
      const res = await apiClient.get<PublicPortfolioBundle>(`/portfolio/${user?.username}`);
      return res.data;
    },
  });

  if (!user) return null;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <PageHeader
        title="My Growth & Skills"
        description="Manage the skills you teach and learn, track your skill credits, portfolio milestones, and peer reputation."
        breadcrumbs={[{ label: "My Growth" }]}
        actions={
          <Button variant="outline" asChild>
            <Link to="/profile/edit">
              <UserPen className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Edit Skills
            </Link>
          </Button>
        }
      />

      <SectionSubnav items={GROWTH_SUBNAV} ariaLabel="My Growth sections" />

      {walletQuery.isLoading && portfolioQuery.isLoading ? (
        <LoadingSkeleton rows={3} />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Coins className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  Available Credits
                </CardDescription>
                <CardTitle className="text-2xl text-navy-900">
                  {walletQuery.data?.available_balance ?? user.credit_balance ?? 0}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Link to="/wallet" className="text-xs font-semibold text-emerald-700 hover:underline">
                  Open Growvia Wallet →
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Award className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  Portfolio & Badges
                </CardDescription>
                <CardTitle className="text-2xl text-navy-900">
                  {portfolioQuery.data?.items?.length ?? 0} items
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Link to="/portfolio" className="text-xs font-semibold text-emerald-700 hover:underline">
                  Manage Portfolio →
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Star className="h-4 w-4 text-amber-500" aria-hidden="true" />
                  Peer Rating
                </CardDescription>
                <CardTitle className="text-2xl text-navy-900">
                  {portfolioQuery.data?.reputation?.average_overall_rating
                    ? `${portfolioQuery.data.reputation.average_overall_rating.toFixed(1)} / 5`
                    : "New peer"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Link to="/reviews" className="text-xs font-semibold text-emerald-700 hover:underline">
                  Reviews & Reputation →
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Terminal className="h-4 w-4 text-navy-700" aria-hidden="true" />
                  Skill Challenges
                </CardDescription>
                <CardTitle className="text-2xl text-navy-900">Practice</CardTitle>
              </CardHeader>
              <CardContent>
                <Link to="/challenges" className="text-xs font-semibold text-emerald-700 hover:underline">
                  Open Challenges →
                </Link>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-lg text-navy-900">
                  Skills I Can Teach ({user.skills_offered.length})
                </CardTitle>
                <CardDescription>Skills you mentor other students on.</CardDescription>
              </CardHeader>
              <CardContent>
                {user.skills_offered.length === 0 ? (
                  <EmptyState
                    icon={TrendingUp}
                    title="No teaching skills added"
                    description="Add skills you can teach so learners can discover and request sessions with you."
                    action={
                      <Button size="sm" asChild>
                        <Link to="/profile/edit">Add Teaching Skills</Link>
                      </Button>
                    }
                  />
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {user.skills_offered.map((s) => (
                      <Badge key={s.id} variant="default" className="px-3 py-1 text-xs">
                        {s.skill.name} · {s.proficiency}
                      </Badge>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-lg text-navy-900">
                  Skills I Want to Learn ({user.skills_wanted.length})
                </CardTitle>
                <CardDescription>Topics used to compute your peer matches.</CardDescription>
              </CardHeader>
              <CardContent>
                {user.skills_wanted.length === 0 ? (
                  <EmptyState
                    icon={TrendingUp}
                    title="No learning goals added"
                    description="Add skills you want to learn to unlock personalized mentor matching."
                    action={
                      <Button size="sm" asChild>
                        <Link to="/profile/edit">Add Learning Skills</Link>
                      </Button>
                    }
                  />
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {user.skills_wanted.map((s) => (
                      <Badge key={s.id} variant="outline" className="px-3 py-1 text-xs">
                        {s.skill.name} · {s.proficiency}
                      </Badge>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
