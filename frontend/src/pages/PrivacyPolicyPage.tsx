import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";

export function PrivacyPolicyPage() {
  return (
    <article className="mx-auto max-w-3xl px-4 py-14 sm:px-6 lg:px-8 space-y-6">
      <div className="space-y-3">
        <Badge variant="outline">Legal</Badge>
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
          Privacy Policy
        </h1>
        <p className="text-sm text-slate-500">Last updated: November 29, 2026</p>
      </div>

      <Separator />

      <section className="space-y-2">
        <h2 className="font-display text-xl font-bold text-navy-900">1. Information We Collect</h2>
        <p className="text-sm leading-relaxed text-slate-600">
          Growvia collects only the information needed to operate a safe, verified multi-college
          student network: your name, username, email address, optional college affiliation,
          declared skills, session bookings, and collaboration messages.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-display text-xl font-bold text-navy-900">
          2. Security & Credential Storage
        </h2>
        <p className="text-sm leading-relaxed text-slate-600">
          Passwords are never stored in plaintext—every password is salted and hashed with
          Argon2id. Refresh tokens are stored exclusively as cryptographic SHA-256 hashes and
          transmitted via HttpOnly cookies.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-display text-xl font-bold text-navy-900">3. How We Use Your Data</h2>
        <p className="text-sm leading-relaxed text-slate-600">
          Your data powers peer discovery, college verification, session scheduling, project
          applications, and safety moderation. Growvia does not sell student personal data to
          advertisers or third-party data brokers.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-display text-xl font-bold text-navy-900">4. Your Controls</h2>
        <p className="text-sm leading-relaxed text-slate-600">
          You may update your profile details, manage skill visibility, block abusive accounts, or
          request account deactivation and data export in accordance with applicable Indian data
          protection standards (DPDP Act).
        </p>
      </section>
    </article>
  );
}
