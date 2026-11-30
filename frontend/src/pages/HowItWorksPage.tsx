import { Award, CalendarCheck2, Layers, MessageSquare, Search, UserCheck } from "lucide-react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const STAGES = [
  {
    icon: UserCheck,
    step: "1. Onboard & Verify College",
    description:
      "Sign up with your email or Google account, add your college, branch, and graduation year, and verify your official college domain.",
  },
  {
    icon: Layers,
    step: "2. Publish Offered & Wanted Skills",
    description:
      "List topics you can help peers with—from React and Python to Figma or placement prep—alongside the skills you want to learn next.",
  },
  {
    icon: Search,
    step: "3. Discover Peers & Project Squads",
    description:
      "Filter mentors and hackathon collaborators either within your own campus or across verified colleges all over India.",
  },
  {
    icon: CalendarCheck2,
    step: "4. Book Structured Sessions",
    description:
      "Request a 1:1 session, code review, or group workshop with clear duration and delivery mode. Mentors confirm and share session details.",
  },
  {
    icon: MessageSquare,
    step: "5. Collaborate in Real Time",
    description:
      "Coordinate directly with your mentor or accepted project squad via real-time messaging and live notifications.",
  },
  {
    icon: Award,
    step: "6. Earn Verified Endorsements",
    description:
      "Once a session is marked completed, participants exchange structured feedback and skill endorsements backed by real activity.",
  },
];

export function HowItWorksPage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-14 sm:px-6 lg:px-8">
      <div className="max-w-3xl space-y-4">
        <Badge>Platform Walkthrough</Badge>
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
          How Growvia works
        </h1>
        <p className="text-base leading-relaxed text-slate-600 sm:text-lg">
          From verifying your college identity to earning verified skill endorsements, every step
          is designed for clarity, safety, and real learning outcomes.
        </p>
      </div>

      <div className="mt-12 grid gap-6 md:grid-cols-2">
        {STAGES.map((stage) => {
          const Icon = stage.icon;
          return (
            <Card key={stage.step}>
              <CardHeader className="flex flex-row items-center gap-3 space-y-0">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-emerald-400">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>
                <CardTitle className="text-lg">{stage.step}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm leading-relaxed text-slate-600">{stage.description}</p>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <div className="mt-12 flex flex-col items-start justify-between gap-4 rounded-2xl bg-emerald-50 border border-emerald-200 p-8 sm:flex-row sm:items-center">
        <div>
          <h2 className="font-display text-xl font-bold text-navy-900">
            Start your Growvia profile today
          </h2>
          <p className="mt-1 text-sm text-slate-700">
            Join students connecting, learning, and evolving across Indian campuses.
          </p>
        </div>
        <Button asChild>
          <Link to="/register">Create Account</Link>
        </Button>
      </div>
    </div>
  );
}
