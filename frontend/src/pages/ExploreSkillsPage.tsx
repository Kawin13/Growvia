import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Compass, Search, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";

import { DISCOVER_SUBNAV } from "@/app/layouts/navigation-config";
import { EmptyState, LoadingSkeleton } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
import { SectionSubnav } from "@/components/common/TabBar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/api-client";
import type { SkillCategoryPublic, SkillPublic } from "@/types/api";

export function ExploreSkillsPage() {
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [searchTerm, setSearchTerm] = useState("");

  const categoriesQuery = useQuery({
    queryKey: ["skills", "categories"],
    queryFn: async () => {
      const res = await apiClient.get<SkillCategoryPublic[]>("/skills/categories");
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

  const filteredSkills = useMemo(() => {
    const items = skillsQuery.data ?? [];
    return items.filter((skill) => {
      const matchesCat =
        selectedCategory === "all" ||
        skill.category === selectedCategory ||
        skill.category_id === selectedCategory;
      const q = searchTerm.trim().toLowerCase();
      const matchesSearch =
        !q ||
        skill.name.toLowerCase().includes(q) ||
        (skill.description ?? "").toLowerCase().includes(q) ||
        skill.category.toLowerCase().includes(q);
      return matchesCat && matchesSearch;
    });
  }, [skillsQuery.data, selectedCategory, searchTerm]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <PageHeader
        title="Explore Skills Catalogue"
        description="Browse verified peer-exchange skills across programming, AI, design, business, and core engineering."
        breadcrumbs={[{ label: "Discover", to: "/discover" }, { label: "Explore Skills" }]}
        actions={
          <Button asChild>
            <Link to="/discover">
              <Compass className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Find Mentors
            </Link>
          </Button>
        }
      />

      <SectionSubnav items={DISCOVER_SUBNAV} ariaLabel="Discover sections" />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" aria-hidden="true" />
          <Input
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search Python, Figma, FastAPI, SQL..."
            aria-label="Search skills"
            className="pl-9"
          />
        </div>

        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          aria-label="Filter by skill category"
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
        >
          <option value="all">All Categories</option>
          {(categoriesQuery.data ?? []).map((cat) => (
            <option key={cat.id} value={cat.slug}>
              {cat.name}
            </option>
          ))}
        </select>
      </div>

      {skillsQuery.isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : filteredSkills.length === 0 ? (
        <EmptyState
          icon={Sparkles}
          title="No matching skills"
          description="Try clearing your search or selecting a different skill category."
          action={
            <Button
              variant="outline"
              onClick={() => {
                setSearchTerm("");
                setSelectedCategory("all");
              }}
            >
              Reset Filters
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredSkills.map((skill) => (
            <Card key={skill.id} className="flex flex-col justify-between border-slate-200/90">
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between gap-2">
                  <CardTitle className="text-base text-navy-900">{skill.name}</CardTitle>
                  <Badge variant="outline" className="capitalize text-[11px]">
                    {skill.category.replace(/-/g, " ")}
                  </Badge>
                </div>
                {skill.description && (
                  <CardDescription className="text-xs line-clamp-2">
                    {skill.description}
                  </CardDescription>
                )}
              </CardHeader>
              <CardContent className="pt-2">
                <Button variant="outline" size="sm" className="w-full" asChild>
                  <Link to={`/discover?skill=${encodeURIComponent(skill.slug)}`}>
                    Find Peers for {skill.name}
                  </Link>
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
