import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";

export function TermsPage() {
  return (
    <article className="mx-auto max-w-3xl px-4 py-14 sm:px-6 lg:px-8 space-y-6">
      <div className="space-y-3">
        <Badge variant="outline">Legal</Badge>
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
          Terms and Conditions
        </h1>
        <p className="text-sm text-slate-500">Last updated: November 29, 2026</p>
      </div>

      <Separator />

      <section className="space-y-2">
        <h2 className="font-display text-xl font-bold text-navy-900">1. Eligibility & Conduct</h2>
        <p className="text-sm leading-relaxed text-slate-600">
          Growvia is intended for college and university students across India. You agree to provide
          accurate academic details, respect fellow learners and mentors, and refrain from
          harassment, spam, plagiarism, or impersonation.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-display text-xl font-bold text-navy-900">
          2. Peer Sessions & Integrity
        </h2>
        <p className="text-sm leading-relaxed text-slate-600">
          Skill-sharing sessions and project collaborations are student-led exchanges. Attempting to
          manipulate reviews, fabricate endorsements, or bypass verification controls may result in
          account suspension.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-display text-xl font-bold text-navy-900">3. Content Ownership</h2>
        <p className="text-sm leading-relaxed text-slate-600">
          You retain ownership of the project descriptions, notes, and portfolio links you publish
          on Growvia, while granting Growvia a limited license to display them within the platform
          for discovery and collaboration.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-display text-xl font-bold text-navy-900">4. Platform Moderation</h2>
        <p className="text-sm leading-relaxed text-slate-600">
          Growvia reserves the right to review reported listings, messages, or accounts and remove
          content that violates community safety or platform integrity.
        </p>
      </section>
    </article>
  );
}
