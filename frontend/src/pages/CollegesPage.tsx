import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Building2, MapPin, Search } from "lucide-react";
import { Link } from "react-router-dom";

import { DISCOVER_SUBNAV } from "@/app/layouts/navigation-config";
import { SectionSubnav } from "@/components/common/TabBar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/features/auth/auth-context";
import { apiClient } from "@/lib/api-client";
import type { CollegeFiltersResponse, CollegePublic, PaginatedResponse } from "@/types/api";

export function CollegesPage() {
  const { isAuthenticated } = useAuth();
  const [searchTerm, setSearchTerm] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [cityFilter, setCityFilter] = useState("");

  const filtersQuery = useQuery({
    queryKey: ["colleges", "filters", stateFilter],
    queryFn: async () => {
      const res = await apiClient.get<CollegeFiltersResponse>("/colleges/filters", {
        params: stateFilter ? { state: stateFilter } : undefined,
      });
      return res.data;
    },
  });

  const collegesQuery = useQuery({
    queryKey: ["colleges", "directory", searchTerm, stateFilter, cityFilter],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<CollegePublic>>("/colleges", {
        params: {
          q: searchTerm || undefined,
          state: stateFilter || undefined,
          city: cityFilter || undefined,
          page_size: 30,
        },
      });
      return res.data;
    },
  });

  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8 space-y-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div className="space-y-2">
          <Badge>India-Wide Campus Directory</Badge>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Colleges on Growvia
          </h1>
          <p className="text-sm text-slate-600">
            Search verified institutions by name, city, or state.
          </p>
        </div>
        {isAuthenticated ? (
          <Button variant="outline" asChild>
            <Link to="/profile/edit">Request College Addition in Profile</Link>
          </Button>
        ) : (
          <Button asChild>
            <Link to="/register">Join & Add Your College</Link>
          </Button>
        )}
      </div>

      <SectionSubnav items={DISCOVER_SUBNAV} ariaLabel="Discover sections" />

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400"
            aria-hidden="true"
          />
          <Input
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search college name or acronym..."
            className="pl-9"
          />
        </div>

        <select
          value={stateFilter}
          onChange={(e) => {
            setStateFilter(e.target.value);
            setCityFilter("");
          }}
          aria-label="Filter by state"
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
        >
          <option value="">All States</option>
          {filtersQuery.data?.states.map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>

        <select
          value={cityFilter}
          onChange={(e) => setCityFilter(e.target.value)}
          aria-label="Filter by city"
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
        >
          <option value="">All Cities</option>
          {filtersQuery.data?.cities.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      {collegesQuery.isLoading ? (
        <p className="text-sm text-slate-500">Loading colleges...</p>
      ) : collegesQuery.data?.items.length === 0 ? (
        <Card>
          <CardContent className="p-8 text-center text-sm text-slate-600">
            No matching colleges found in the directory.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {collegesQuery.data?.items.map((college) => (
            <Card key={college.id}>
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between gap-2">
                  <Building2 className="h-5 w-5 shrink-0 text-emerald-600" aria-hidden="true" />
                  <Badge variant={college.verification_status === "verified" ? "default" : "muted"}>
                    {college.verification_status}
                  </Badge>
                </div>
                <CardTitle className="text-base leading-snug">{college.name}</CardTitle>
                <CardDescription className="capitalize">
                  {college.institution_type.replace("_", " ")}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <p className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                  <MapPin className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                  {college.city}, {college.state}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
