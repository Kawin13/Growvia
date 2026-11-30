import {
  ArrowRight,
  Award,
  Building2,
  Clock,
  Globe2,
  MapPin,
  ShieldCheck,
  Sparkles,
  Star,
  User,
} from "lucide-react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { DiscoverStudentCard as DiscoverStudentCardType } from "@/types/api";

interface StudentDiscoveryCardProps {
  student: DiscoverStudentCardType;
}

function formatLearningFormat(fmt: string): string {
  return fmt.replace(/_/g, " ");
}

export function StudentDiscoveryCard({ student }: StudentDiscoveryCardProps) {
  return (
    <Card className="flex h-full flex-col justify-between transition-shadow hover:shadow-md">
      <CardContent className="p-5 space-y-4">
        {/* Header: Avatar, Name, Match Score */}
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3 min-w-0">
            <div className="h-12 w-12 shrink-0 overflow-hidden rounded-xl border border-slate-200 bg-slate-100 flex items-center justify-center">
              {student.avatar_url ? (
                <img
                  src={student.avatar_url}
                  alt={`${student.full_name} avatar`}
                  className="h-full w-full object-cover"
                />
              ) : (
                <User className="h-6 w-6 text-slate-400" aria-hidden="true" />
              )}
            </div>
            <div className="min-w-0">
              <h2 className="truncate font-display text-lg font-bold text-navy-900">
                {student.full_name}
              </h2>
              <p className="text-xs font-medium text-slate-500">@{student.username}</p>
            </div>
          </div>

          {student.match_score !== null && (
            <Badge className="shrink-0 bg-emerald-100 text-emerald-800 border-emerald-200">
              {student.match_score}% Match
            </Badge>
          )}
        </div>

        {/* College & Location */}
        <div className="space-y-1 text-xs text-slate-600">
          {student.college_name && (
            <div className="flex items-center gap-1.5 text-slate-700 font-medium">
              <Building2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
              <span className="truncate">{student.college_name}</span>
              {student.college_verified && (
                <ShieldCheck
                  className="h-3.5 w-3.5 shrink-0 text-emerald-600"
                  aria-label="Verified college"
                />
              )}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            {(student.degree || student.branch) && (
              <span>
                {[student.degree, student.branch].filter(Boolean).join(" · ")}
                {student.graduation_year ? ` '${String(student.graduation_year).slice(-2)}` : ""}
              </span>
            )}
            {(student.city || student.state) && (
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3 w-3 text-slate-400" aria-hidden="true" />
                {[student.city, student.state].filter(Boolean).join(", ")}
              </span>
            )}
          </div>
        </div>

        {/* Match Reasons */}
        {student.match_reasons.length > 0 && (
          <div className="rounded-lg border border-emerald-100 bg-emerald-50/70 p-2.5 space-y-1">
            <p className="flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider text-emerald-800">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              Why you match
            </p>
            <ul className="space-y-0.5 text-xs text-emerald-900">
              {student.match_reasons.slice(0, 3).map((reason) => (
                <li key={reason}>• {reason}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Skills Taught */}
        <div className="space-y-1.5">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Can Teach
          </p>
          {student.skills_offered.length === 0 ? (
            <p className="text-xs text-slate-400">No teaching skills listed yet.</p>
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {student.skills_offered.slice(0, 4).map((item) => (
                <Badge key={item.id} className="text-[11px] py-0.5">
                  {item.skill.name} · <span className="capitalize">{item.proficiency}</span>
                </Badge>
              ))}
              {student.skills_offered.length > 4 && (
                <Badge variant="outline" className="text-[11px] py-0.5">
                  +{student.skills_offered.length - 4} more
                </Badge>
              )}
            </div>
          )}
        </div>

        {/* Skills Wanted */}
        <div className="space-y-1.5">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Wants to Learn
          </p>
          {student.skills_wanted.length === 0 ? (
            <p className="text-xs text-slate-400">Open to exploring topics.</p>
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {student.skills_wanted.slice(0, 3).map((item) => (
                <Badge key={item.id} variant="outline" className="text-[11px] py-0.5">
                  {item.skill.name}
                </Badge>
              ))}
              {student.skills_wanted.length > 3 && (
                <Badge variant="outline" className="text-[11px] py-0.5">
                  +{student.skills_wanted.length - 3} more
                </Badge>
              )}
            </div>
          )}
        </div>
      </CardContent>

      {/* Footer: Availability, Contributions, Ratings, Connect */}
      <div className="border-t border-slate-100 bg-slate-50/70 px-5 py-3.5 space-y-3 rounded-b-xl">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            {student.weekly_availability_hours} hrs/wk ·{" "}
            <span className="capitalize">{formatLearningFormat(student.preferred_learning_format)}</span>
          </span>
          <span className="inline-flex items-center gap-1">
            <Globe2 className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            {student.preferred_language}
          </span>
        </div>

        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 text-xs font-medium text-slate-700">
            <span className="inline-flex items-center gap-1" title="Verified peer sessions">
              <Award className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
              {student.completed_sessions_count} sessions
            </span>
            <span className="inline-flex items-center gap-1" title="Peer review rating">
              <Star className="h-3.5 w-3.5 text-amber-500" aria-hidden="true" />
              {student.average_rating !== null
                ? `${student.average_rating.toFixed(1)} (${student.reviews_count})`
                : "New peer"}
            </span>
          </div>

          <Button size="sm" variant="navy" asChild>
            <Link to={`/u/${student.username}`}>
              Connect
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </Button>
        </div>
      </div>
    </Card>
  );
}
