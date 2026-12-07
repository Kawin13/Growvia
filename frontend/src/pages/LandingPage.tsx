import {
  ArrowRight,
  BookOpenCheck,
  Building2,
  CheckCircle2,
  Compass,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const CORE_PILLARS = [
  {
    icon: Users,
    title: "Cross-Campus Skill Exchange",
    description:
      "Learn directly from peer practitioners across Indian engineering, design, management, and science colleges—without campus walls.",
  },
  {
    icon: BookOpenCheck,
    title: "Structured Peer Sessions",
    description:
      "Book focused 1:1 code reviews, portfolio critiques, mock interviews, and study circles with clear agendas and completion tracking.",
  },
  {
    icon: Compass,
    title: "Hackathon & Project Squads",
    description:
      "Form balanced teams for Smart India Hackathon, open-source sprints, and startup MVPs based on complementary skills.",
  },
  {
    icon: ShieldCheck,
    title: "College-Verified Reputation",
    description:
      "Endorsements and session reviews are unlocked only after completed sessions, anchored to verified institutional identities.",
  },
];

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Verify your student identity",
    detail: "Create your account and link your Indian college affiliation with domain verification.",
  },
  {
    step: "02",
    title: "Map skills offered & wanted",
    detail: "Share what you can mentor peers on alongside the exact skills you want to build next.",
  },
  {
    step: "03",
    title: "Connect, collaborate & evolve",
    detail: "Schedule sessions, join multi-college squads, and build verifiable career proof.",
  },
];

export function LandingPage() {
  return (
    <div>
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-border bg-background">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 h-96 w-96 rounded-full bg-emerald-100/70 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 -left-24 h-80 w-80 rounded-full bg-honey-400/15 blur-3xl"
        />
        <div className="relative mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24 lg:px-8">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            <div className="lg:col-span-7 space-y-6">
              <Badge variant="default" className="px-3.5 py-1.5">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                India-Wide Multi-College Student Network
              </Badge>

              <h1 className="font-display text-4xl font-semibold tracking-tight text-navy-900 sm:text-5xl lg:text-[3.5rem] lg:leading-[1.08]">
                Learn real skills from peers.{" "}
                <em className="italic font-medium text-emerald-600">Grow across campuses.</em>
              </h1>

              <p className="max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
                <strong>Growvia</strong> connects ambitious college students across India to share
                practical skills, mentor one another through structured sessions, form hackathon
                squads, and build credible proof of career readiness.
              </p>

              <div className="flex flex-col gap-3 pt-2 sm:flex-row sm:items-center">
                <Button size="lg" asChild>
                  <Link to="/register">
                    Create Student Account
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
                <Button size="lg" variant="outline" asChild>
                  <Link to="/how-it-works">Explore How It Works</Link>
                </Button>
              </div>

              <p className="text-xs font-medium tracking-wide text-slate-500">
                CONNECT. LEARN. EVOLVE.
              </p>
            </div>

            <div className="lg:col-span-5">
              <div className="rounded-2xl border border-navy-800/15 bg-navy-900 p-6 text-white shadow-xl sm:p-8">
                <div className="flex items-center justify-between border-b border-white/10 pb-4">
                  <div className="flex items-center gap-2.5">
                    <Building2 className="h-5 w-5 text-emerald-400" aria-hidden="true" />
                    <span className="font-display text-sm font-bold tracking-wide">
                      Built for Student Builders
                    </span>
                  </div>
                  <span className="rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
                    Verified Trust
                  </span>
                </div>

                <ul className="mt-6 space-y-4 text-sm text-slate-200">
                  <li className="flex items-start gap-3">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                    <span>
                      <strong className="text-white">Multi-campus discovery:</strong> Find peers
                      within your college or collaborate across institutions nationwide.
                    </span>
                  </li>
                  <li className="flex items-start gap-3">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                    <span>
                      <strong className="text-white">Zero vanity metrics:</strong> Endorsements
                      come strictly from completed peer sessions and real collaboration.
                    </span>
                  </li>
                  <li className="flex items-start gap-3">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                    <span>
                      <strong className="text-white">Security first:</strong> Institutional email
                      verification, Argon2id credentials, and private student messaging.
                    </span>
                  </li>
                </ul>

                <div className="mt-6 rounded-xl bg-navy-800/90 p-4 border border-white/10">
                  <p className="text-xs uppercase tracking-wider text-emerald-300 font-semibold">
                    Tagline
                  </p>
                  <p className="mt-1 font-display text-lg font-bold text-white">
                    Connect. Learn. Evolve.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Core Pillars */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
        <div className="max-w-2xl">
          <h2 className="font-display text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
            Designed around how college students actually grow
          </h2>
          <p className="mt-3 text-base text-slate-600">
            Every capability in Growvia focuses on practical skill exchange and accountable peer
            collaboration.
          </p>
        </div>

        <div className="mt-10 grid gap-6 sm:grid-cols-2">
          {CORE_PILLARS.map((pillar) => {
            const Icon = pillar.icon;
            return (
              <Card key={pillar.title} className="transition-shadow hover:shadow-md">
                <CardHeader>
                  <div className="mb-2 flex h-11 w-11 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200/70">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <CardTitle>{pillar.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <CardDescription className="text-sm leading-relaxed">
                    {pillar.description}
                  </CardDescription>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      {/* 3-Step Flow */}
      <section className="border-y border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <h2 className="font-display text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                Three steps from campus silo to nationwide growth
              </h2>
              <p className="mt-2 text-slate-600">
                Simple onboarding built for students from first-year learners to final-year mentors.
              </p>
            </div>
            <Button variant="link" asChild className="px-0">
              <Link to="/how-it-works">
                Read full walkthrough <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {WORKFLOW_STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-6"
              >
                <span className="font-display text-sm font-extrabold text-emerald-700">
                  STEP {item.step}
                </span>
                <h3 className="mt-2 font-display text-lg font-bold text-navy-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{item.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Banner */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="flex flex-col items-start justify-between gap-6 rounded-2xl bg-navy-900 px-6 py-10 text-white sm:px-10 md:flex-row md:items-center">
          <div className="max-w-xl space-y-2">
            <h2 className="font-display text-2xl font-bold sm:text-3xl">
              Ready to build with peers across India?
            </h2>
            <p className="text-sm text-slate-300 sm:text-base">
              Register your student account in under a minute and start shaping your verified skill
              profile.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button size="lg" asChild>
              <Link to="/register">Get Started</Link>
            </Button>
            <Button
              size="lg"
              variant="outline"
              asChild
              className="border-slate-600 bg-transparent text-white hover:bg-navy-800 hover:text-white"
            >
              <Link to="/sign-in">Sign In</Link>
            </Button>
          </div>
        </div>
      </section>
    </div>
  );
}
