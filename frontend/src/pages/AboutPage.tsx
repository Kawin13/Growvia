import { GraduationCap, HeartHandshake, Lock, Target } from "lucide-react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const PRINCIPLES = [
  {
    icon: GraduationCap,
    title: "Built for Indian Campuses",
    text: "Students across Tier-1, Tier-2, and Tier-3 colleges deserve equal access to practical peer mentorship, project teammates, and career roadmaps.",
  },
  {
    icon: HeartHandshake,
    title: "Mutual Skill Exchange",
    text: "Every student is both a learner and a contributor. Teaching peers deepens mastery while building a verified track record.",
  },
  {
    icon: Lock,
    title: "Authentic Verification",
    text: "We verify college affiliations and gate skill endorsements behind completed peer sessions so credibility cannot be faked.",
  },
  {
    icon: Target,
    title: "Outcome-Oriented Growth",
    text: "Growvia focuses on tangible deliverables—code reviews, mock interviews, hackathon squads, and completed learning milestones.",
  },
];

export function AboutPage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-14 sm:px-6 lg:px-8">
      <div className="max-w-3xl space-y-4">
        <Badge>About Growvia</Badge>
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
          Bridging India’s college talent through peer-to-peer learning
        </h1>
        <p className="text-base leading-relaxed text-slate-600 sm:text-lg">
          Across thousands of colleges in India, driven students are learning modern engineering,
          design, analytics, and product skills in isolation. Growvia exists to connect those
          campuses into one trusted, student-first learning ecosystem.
        </p>
      </div>

      <div className="mt-12 grid gap-6 sm:grid-cols-2">
        {PRINCIPLES.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.title}>
              <CardHeader>
                <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>
                <CardTitle className="text-lg">{item.title}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm leading-relaxed text-slate-600">{item.text}</p>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <div className="mt-12 rounded-2xl border border-slate-200 bg-white p-8 flex flex-col justify-between gap-6 sm:flex-row sm:items-center">
        <div>
          <h2 className="font-display text-xl font-bold text-navy-900">
            Connect. Learn. Evolve.
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Explore how peer sessions and cross-campus squads work in practice.
          </p>
        </div>
        <div className="flex gap-3">
          <Button variant="outline" asChild>
            <Link to="/how-it-works">How It Works</Link>
          </Button>
          <Button asChild>
            <Link to="/register">Join Growvia</Link>
          </Button>
        </div>
      </div>
    </div>
  );
}
