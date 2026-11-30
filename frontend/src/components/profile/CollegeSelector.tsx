import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, CheckCircle2, PlusCircle, Search } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  CollegeFiltersResponse,
  CollegePublic,
  CollegeRequestPublic,
  PaginatedResponse,
} from "@/types/api";

interface CollegeSelectorProps {
  selectedCollegeId: string | null;
  selectedCollegeName: string | null;
  onSelect: (college: CollegePublic) => void;
}

export function CollegeSelector({
  selectedCollegeId,
  selectedCollegeName,
  onSelect,
}: CollegeSelectorProps) {
  const queryClient = useQueryClient();
  const [searchTerm, setSearchTerm] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [cityFilter, setCityFilter] = useState("");
  const [showRequestForm, setShowRequestForm] = useState(false);

  const [reqName, setReqName] = useState("");
  const [reqCity, setReqCity] = useState("");
  const [reqState, setReqState] = useState("");
  const [reqType, setReqType] = useState("engineering");
  const [reqWebsite, setReqWebsite] = useState("");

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
    queryKey: ["colleges", "search", searchTerm, stateFilter, cityFilter],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<CollegePublic>>("/colleges", {
        params: {
          q: searchTerm || undefined,
          state: stateFilter || undefined,
          city: cityFilter || undefined,
          page_size: 12,
        },
      });
      return res.data;
    },
  });

  const requestMutation = useMutation({
    mutationFn: async () => {
      const res = await apiClient.post<CollegeRequestPublic>("/colleges/requests", {
        college_name: reqName,
        city: reqCity,
        state: reqState,
        institution_type: reqType,
        official_website: reqWebsite || null,
      });
      return res.data;
    },
    onSuccess: () => {
      setReqName("");
      setReqCity("");
      setReqState("");
      setReqWebsite("");
      void queryClient.invalidateQueries({ queryKey: ["colleges", "requests", "me"] });
    },
  });

  const reqError =
    requestMutation.error instanceof ApiClientError
      ? requestMutation.error.message
      : null;

  return (
    <div className="space-y-4">
      {selectedCollegeName && (
        <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50/70 px-3.5 py-2.5">
          <div className="flex items-center gap-2 text-sm font-medium text-navy-900">
            <Building2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
            <span>Selected: {selectedCollegeName}</span>
          </div>
          <Badge>Selected</Badge>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400"
            aria-hidden="true"
          />
          <Input
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search college across India..."
            className="pl-9"
            aria-label="Search college by name"
          />
        </div>

        <select
          value={stateFilter}
          onChange={(e) => {
            setStateFilter(e.target.value);
            setCityFilter("");
          }}
          aria-label="Filter colleges by state"
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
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
          aria-label="Filter colleges by city"
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
        >
          <option value="">All Cities</option>
          {filtersQuery.data?.cities.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      <div className="max-h-56 overflow-y-auto rounded-lg border border-slate-200 divide-y divide-slate-100 bg-white">
        {collegesQuery.isLoading && (
          <p className="p-3 text-sm text-slate-500">Searching colleges...</p>
        )}
        {!collegesQuery.isLoading && collegesQuery.data?.items.length === 0 && (
          <div className="p-4 text-sm text-slate-600 space-y-2">
            <p>No matching colleges found in the directory.</p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setShowRequestForm(true)}
            >
              <PlusCircle className="h-4 w-4" aria-hidden="true" />
              Request to add your college
            </Button>
          </div>
        )}
        {collegesQuery.data?.items.map((college) => {
          const isSelected = selectedCollegeId === college.id;
          return (
            <button
              key={college.id}
              type="button"
              onClick={() => onSelect(college)}
              className={`w-full flex items-center justify-between gap-3 px-3.5 py-2.5 text-left transition-colors cursor-pointer ${
                isSelected ? "bg-emerald-50" : "hover:bg-slate-50"
              }`}
            >
              <div>
                <p className="text-sm font-semibold text-navy-900">{college.name}</p>
                <p className="text-xs text-slate-500">
                  {college.city}, {college.state} · {college.institution_type.replace("_", " ")}
                </p>
              </div>
              <Badge variant={college.verification_status === "verified" ? "default" : "muted"}>
                {college.verification_status}
              </Badge>
            </button>
          );
        })}
      </div>

      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => setShowRequestForm((prev) => !prev)}
          className="text-xs font-semibold text-emerald-700 hover:underline cursor-pointer"
        >
          {showRequestForm ? "Hide manual college request" : "Can't find your college? Request addition"}
        </button>
      </div>

      {showRequestForm && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
          <p className="text-sm font-semibold text-navy-900">
            Submit Manual College Addition Request
          </p>
          {reqError && (
            <Alert variant="destructive">
              <span>{reqError}</span>
            </Alert>
          )}
          {requestMutation.data && (
            <Alert variant="success">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                Submitted request for <strong>{requestMutation.data.college_name}</strong> (status:{" "}
                {requestMutation.data.status}).
              </span>
            </Alert>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1 sm:col-span-2">
              <Label htmlFor="req-college-name">Official College Name</Label>
              <Input
                id="req-college-name"
                value={reqName}
                onChange={(e) => setReqName(e.target.value)}
                placeholder="e.g., PSG College of Technology"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="req-college-city">City</Label>
              <Input
                id="req-college-city"
                value={reqCity}
                onChange={(e) => setReqCity(e.target.value)}
                placeholder="Coimbatore"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="req-college-state">State</Label>
              <Input
                id="req-college-state"
                value={reqState}
                onChange={(e) => setReqState(e.target.value)}
                placeholder="Tamil Nadu"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="req-college-type">Institution Type</Label>
              <select
                id="req-college-type"
                value={reqType}
                onChange={(e) => setReqType(e.target.value)}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="engineering">Engineering</option>
                <option value="university">University</option>
                <option value="management">Management</option>
                <option value="design">Design</option>
                <option value="arts_science">Arts & Science</option>
                <option value="medical">Medical</option>
                <option value="polytechnic">Polytechnic</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="req-college-web">Official Website (optional)</Label>
              <Input
                id="req-college-web"
                value={reqWebsite}
                onChange={(e) => setReqWebsite(e.target.value)}
                placeholder="https://www.college.edu.in"
              />
            </div>
          </div>
          <Button
            type="button"
            size="sm"
            disabled={requestMutation.isPending || !reqName || !reqCity || !reqState}
            onClick={() => requestMutation.mutate()}
          >
            {requestMutation.isPending ? "Submitting..." : "Submit College Request"}
          </Button>
        </div>
      )}
    </div>
  );
}
