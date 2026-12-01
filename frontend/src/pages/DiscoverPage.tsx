import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Compass, RotateCcw, Search, SlidersHorizontal, Sparkles, Users } from "lucide-react";
import { Link } from "react-router-dom";

import { DISCOVER_SUBNAV } from "@/app/layouts/navigation-config";
import { SectionSubnav } from "@/components/common/TabBar";
import { FeatureExplainer } from "@/components/common/UxHelpers";
import { StudentDiscoveryCard } from "@/components/discover/StudentDiscoveryCard";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  CollegeFiltersResponse,
  CollegePublic,
  DiscoverStudentCard,
  LearningFormat,
  PaginatedResponse,
  SkillCategoryPublic,
  SkillProficiency,
  SkillPublic,
} from "@/types/api";

export function DiscoverPage() {
  const { isAuthenticated } = useAuth();
  const [mode, setMode] = useState<"matches" | "browse">(
    isAuthenticated ? "matches" : "browse"
  );
  const [searchText, setSearchText] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [skillId, setSkillId] = useState("");
  const [collegeId, setCollegeId] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [cityFilter, setCityFilter] = useState("");
  const [proficiency, setProficiency] = useState<"" | SkillProficiency>("");
  const [learningFormat, setLearningFormat] = useState<"" | LearningFormat>("");
  const [minAvailability, setMinAvailability] = useState("");
  const [showMoreFilters, setShowMoreFilters] = useState(false);
  const [page, setPage] = useState(1);

  const effectiveMode = isAuthenticated ? mode : "browse";

  const categoriesQuery = useQuery({
    queryKey: ["skills", "categories"],
    queryFn: async () => {
      const res = await apiClient.get<SkillCategoryPublic[]>("/skills/categories");
      return res.data;
    },
  });

  const skillsQuery = useQuery({
    queryKey: ["skills", "catalog", categoryId],
    queryFn: async () => {
      const res = await apiClient.get<SkillPublic[]>("/skills", {
        params: categoryId ? { category_id: categoryId } : undefined,
      });
      return res.data;
    },
  });

  const collegeFiltersQuery = useQuery({
    queryKey: ["colleges", "filters", stateFilter],
    queryFn: async () => {
      const res = await apiClient.get<CollegeFiltersResponse>("/colleges/filters", {
        params: stateFilter ? { state: stateFilter } : undefined,
      });
      return res.data;
    },
  });

  const collegesQuery = useQuery({
    queryKey: ["colleges", "dropdown", stateFilter],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<CollegePublic>>("/colleges", {
        params: {
          ...(stateFilter ? { state: stateFilter } : {}),
          page_size: 50,
        },
      });
      return res.data.items;
    },
  });

  const discoveryQuery = useQuery({
    queryKey: [
      "discover",
      "students",
      effectiveMode,
      searchText,
      skillId,
      collegeId,
      stateFilter,
      cityFilter,
      proficiency,
      learningFormat,
      minAvailability,
      page,
    ],
    queryFn: async () => {
      const params: Record<string, string | number> = {
        mode: effectiveMode,
        page,
        page_size: 12,
      };
      if (searchText.trim()) params.q = searchText.trim();
      if (skillId) params.skill_id = skillId;
      if (collegeId) params.college_id = collegeId;
      if (stateFilter) params.state = stateFilter;
      if (cityFilter) params.city = cityFilter;
      if (proficiency) params.proficiency = proficiency;
      if (learningFormat) params.learning_format = learningFormat;
      if (minAvailability) params.min_availability_hours = Number(minAvailability);

      const res = await apiClient.get<PaginatedResponse<DiscoverStudentCard>>(
        "/discover/students",
        { params }
      );
      return res.data;
    },
  });

  const handleResetFilters = () => {
    setSearchText("");
    setCategoryId("");
    setSkillId("");
    setCollegeId("");
    setStateFilter("");
    setCityFilter("");
    setProficiency("");
    setLearningFormat("");
    setMinAvailability("");
    setPage(1);
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      {/* Header & Mode Switch */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 border border-emerald-200 mb-2">
            <Compass className="h-3.5 w-3.5" aria-hidden="true" />
            Peer Discovery & Skill Matching
          </div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Find Students to Learn & Build With
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Search verified Indian college peers by skill, proficiency, availability, campus, and
            transparent rule-based match reasons.
          </p>
        </div>

        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-1.5 self-start">
          {isAuthenticated ? (
            <>
              <Button
                type="button"
                size="sm"
                variant={effectiveMode === "matches" ? "navy" : "ghost"}
                onClick={() => {
                  setMode("matches");
                  setPage(1);
                }}
              >
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                Best Matches
              </Button>
              <Button
                type="button"
                size="sm"
                variant={effectiveMode === "browse" ? "navy" : "ghost"}
                onClick={() => {
                  setMode("browse");
                  setPage(1);
                }}
              >
                <Users className="h-4 w-4" aria-hidden="true" />
                Browse All
              </Button>
            </>
          ) : (
            <Button size="sm" variant="outline" asChild>
              <Link to="/sign-in">Sign in for personalized matches</Link>
            </Button>
          )}
        </div>
      </div>

      <SectionSubnav items={DISCOVER_SUBNAV} ariaLabel="Discover sections" />

      <FeatureExplainer
        title="Find Students"
        whatItDoes="Find students from different colleges who can teach you a skill or swap skills with you."
        whenToUse="Use this when you want to learn something from another student. For a single quick question, try Get Quick Help."
        action={
          <Button variant="outline" size="sm" asChild>
            <Link to="/quick-help">Need Quick Help Instead?</Link>
          </Button>
        }
      />

      {/* Filters Card */}
      <Card>
        <CardContent className="p-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="space-y-1.5 sm:col-span-2 lg:col-span-2">
              <Label htmlFor="discover-search">Search by skill, student name, or college</Label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <Input
                  id="discover-search"
                  value={searchText}
                  onChange={(e) => {
                    setSearchText(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Search Python, Java, UI/UX, or IIT Madras..."
                  className="pl-9"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="discover-skill">Filter by Skill</Label>
              <select
                id="discover-skill"
                value={skillId}
                onChange={(e) => {
                  setSkillId(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">Any Skill</option>
                {skillsQuery.data?.map((skill) => (
                  <option key={skill.id} value={skill.id}>
                    {skill.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center justify-between pt-1">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setShowMoreFilters((prev) => !prev)}
              aria-expanded={showMoreFilters}
            >
              <SlidersHorizontal className="mr-1.5 h-4 w-4" aria-hidden="true" />
              {showMoreFilters ? "Hide Advanced Filters" : "More Filters (College, Location, Level)"}
            </Button>
          </div>

          {showMoreFilters && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 border-t border-slate-100 pt-4">
            <div className="space-y-1.5">
              <Label htmlFor="discover-category">Skill Category</Label>
              <select
                id="discover-category"
                value={categoryId}
                onChange={(e) => {
                  setCategoryId(e.target.value);
                  setSkillId("");
                  setPage(1);
                }}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">All Categories</option>
                {categoriesQuery.data?.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="discover-proficiency">Mentor Proficiency</Label>
              <select
                id="discover-proficiency"
                value={proficiency}
                onChange={(e) => {
                  setProficiency(e.target.value as "" | SkillProficiency);
                  setPage(1);
                }}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">Any Level</option>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="discover-college">College</Label>
              <select
                id="discover-college"
                value={collegeId}
                onChange={(e) => {
                  setCollegeId(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">All Colleges</option>
                {collegesQuery.data?.map((col) => (
                  <option key={col.id} value={col.id}>
                    {col.short_name ? `${col.short_name} — ${col.city}` : `${col.name} — ${col.city}`}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="discover-state">State</Label>
              <select
                id="discover-state"
                value={stateFilter}
                onChange={(e) => {
                  setStateFilter(e.target.value);
                  setCityFilter("");
                  setPage(1);
                }}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">All States</option>
                {collegeFiltersQuery.data?.states.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="discover-city">City</Label>
              <select
                id="discover-city"
                value={cityFilter}
                onChange={(e) => {
                  setCityFilter(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">All Cities</option>
                {collegeFiltersQuery.data?.cities.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1.5">
                <Label htmlFor="discover-format">Format</Label>
                <select
                  id="discover-format"
                  value={learningFormat}
                  onChange={(e) => {
                    setLearningFormat(e.target.value as "" | LearningFormat);
                    setPage(1);
                  }}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm"
                >
                  <option value="">Any</option>
                  <option value="one_on_one">1-on-1</option>
                  <option value="group_study">Group Study</option>
                  <option value="project_based">Project-Based</option>
                  <option value="async_review">Async Review</option>
                  <option value="flexible">Flexible</option>
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="discover-availability">Min Hrs/Wk</Label>
                <select
                  id="discover-availability"
                  value={minAvailability}
                  onChange={(e) => {
                    setMinAvailability(e.target.value);
                    setPage(1);
                  }}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm"
                >
                  <option value="">Any</option>
                  <option value="2">2+ hrs</option>
                  <option value="4">4+ hrs</option>
                  <option value="8">8+ hrs</option>
                </select>
              </div>
            </div>
          </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <p className="text-xs text-slate-500">
              {discoveryQuery.data
                ? `Showing ${discoveryQuery.data.items.length} of ${discoveryQuery.data.total} eligible students`
                : "Querying verified students..."}
            </p>
            <Button type="button" size="sm" variant="ghost" onClick={handleResetFilters}>
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset filters
            </Button>
          </div>
        </CardContent>
      </Card>

      {discoveryQuery.error && (
        <Alert variant="destructive">
          {discoveryQuery.error instanceof ApiClientError
            ? discoveryQuery.error.message
            : "Could not load student discovery results."}
        </Alert>
      )}

      {discoveryQuery.isLoading ? (
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div
              key={idx}
              className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white"
            />
          ))}
        </div>
      ) : discoveryQuery.data && discoveryQuery.data.items.length === 0 ? (
        <Card>
          <CardContent className="py-14 text-center space-y-3">
            <p className="font-display text-lg font-bold text-navy-900">
              No matching students found
            </p>
            <p className="text-sm text-slate-600 max-w-md mx-auto">
              Try broadening your skill, campus, or location filters, or switch between Best Matches
              and Browse All.
            </p>
            <Button type="button" variant="outline" onClick={handleResetFilters}>
              Clear all filters
            </Button>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {discoveryQuery.data?.items.map((student) => (
              <StudentDiscoveryCard key={student.id} student={student} />
            ))}
          </div>

          {discoveryQuery.data && discoveryQuery.data.total_pages > 1 && (
            <div className="flex items-center justify-between border-t border-slate-200 pt-4">
              <p className="text-sm text-slate-600">
                Page {discoveryQuery.data.page} of {discoveryQuery.data.total_pages}
              </p>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={discoveryQuery.data.page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={discoveryQuery.data.page >= discoveryQuery.data.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
