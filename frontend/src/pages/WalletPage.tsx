import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowDownLeft, ArrowUpRight, Coins, Info, Lock, Wallet } from "lucide-react";
import { Link } from "react-router-dom";

import { GROWTH_SUBNAV } from "@/app/layouts/navigation-config";
import { SectionSubnav } from "@/components/common/TabBar";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  CreditLedgerTransactionPublic,
  CreditPolicyPublic,
  CreditWalletPublic,
  PaginatedResponse,
} from "@/types/api";

export function WalletPage() {
  const [statusFilter, setStatusFilter] = useState("all");
  const [page, setPage] = useState(1);

  const walletQuery = useQuery({
    queryKey: ["wallet", "me"],
    queryFn: async () => {
      const res = await apiClient.get<CreditWalletPublic>("/wallet/me");
      return res.data;
    },
  });

  const policyQuery = useQuery({
    queryKey: ["wallet", "policy"],
    queryFn: async () => {
      const res = await apiClient.get<CreditPolicyPublic>("/wallet/policy");
      return res.data;
    },
  });

  const txQuery = useQuery({
    queryKey: ["wallet", "transactions", statusFilter, page],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<CreditLedgerTransactionPublic>>(
        "/wallet/me/transactions",
        {
          params: { status: statusFilter, page, page_size: 20 },
        }
      );
      return res.data;
    },
  });

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 border border-emerald-200 mb-2">
            <Wallet className="h-3.5 w-3.5" aria-hidden="true" />
            Non-Monetary Skill Credit Ledger
          </div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Skill Credit Wallet
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Track available credits, held session credits, earned teaching rewards, and immutable
            ledger history.
          </p>
        </div>

        <div className="flex gap-2">
          <Button variant="outline" asChild>
            <Link to="/discover">Find Peers</Link>
          </Button>
          <Button variant="navy" asChild>
            <Link to="/learning-sessions">Learning Sessions</Link>
          </Button>
        </div>
      </div>

      <SectionSubnav items={GROWTH_SUBNAV} ariaLabel="My Growth sections" />

      <Alert className="border-slate-200 bg-slate-50 text-slate-800">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-navy-700" aria-hidden="true" />
        <div className="text-xs sm:text-sm space-y-1">
          <p className="font-semibold text-navy-900">How Growvia Credits Work</p>
          <p>
            Earn credits by teaching other students and spend credits when learning from peers.
            Credits are settled after both students confirm session completion. Cancelled sessions
            release held credits, and disputed sessions require review. Growvia credits are internal,
            non-monetary learning points — they have no monetary value and are not cash or withdrawable money.
          </p>
        </div>
      </Alert>

      {walletQuery.error && (
        <Alert variant="destructive">
          {walletQuery.error instanceof ApiClientError
            ? walletQuery.error.message
            : "Could not load wallet summary."}
        </Alert>
      )}

      {walletQuery.data && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Available Credits</CardDescription>
              <CardTitle className="font-display text-3xl font-extrabold text-emerald-700 flex items-center gap-2">
                <Coins className="h-6 w-6" aria-hidden="true" />
                {walletQuery.data.available_balance}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-slate-500">
              Ready to hold for new learning sessions
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Held (Pending Settlement)</CardDescription>
              <CardTitle className="font-display text-3xl font-extrabold text-amber-700 flex items-center gap-2">
                <Lock className="h-5 w-5" aria-hidden="true" />
                {walletQuery.data.held_balance}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-slate-500">
              {walletQuery.data.pending_transactions_count} active hold / frozen record(s)
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Total Credits Earned</CardDescription>
              <CardTitle className="font-display text-3xl font-extrabold text-navy-900 flex items-center gap-2">
                <ArrowDownLeft className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                {walletQuery.data.total_earned}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-slate-500">
              Earned from confirmed teaching sessions
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Total Credits Spent</CardDescription>
              <CardTitle className="font-display text-3xl font-extrabold text-navy-900 flex items-center gap-2">
                <ArrowUpRight className="h-5 w-5 text-slate-500" aria-hidden="true" />
                {walletQuery.data.total_spent}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-slate-500">
              Settled after completed learning sessions
            </CardContent>
          </Card>
        </div>
      )}

      {policyQuery.data && (
        <Card>
          <CardContent className="p-4 flex flex-wrap items-center justify-between gap-3 text-sm">
            <div>
              <p className="font-semibold text-navy-900">Active Growvia Credit Policy</p>
              <p className="text-xs text-slate-600">
                Standard {policyQuery.data.default_session_duration_minutes}-minute session:{" "}
                <strong>{policyQuery.data.teach_credits_per_session} credits earned</strong> by
                mentor · <strong>{policyQuery.data.learn_credits_per_session} credits spent</strong>{" "}
                by learner.
              </p>
            </div>
            <Badge variant="outline">Starter grant: {policyQuery.data.starter_credits} credits</Badge>
          </CardContent>
        </Card>
      )}

      {/* Transaction History */}
      <Card>
        <CardHeader>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Ledger Transaction History</CardTitle>
              <CardDescription>
                Auditable double-entry history backed by PostgreSQL locks & idempotency keys.
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {["all", "pending", "completed", "frozen", "released"].map((st) => (
                <Button
                  key={st}
                  type="button"
                  size="sm"
                  variant={statusFilter === st ? "navy" : "outline"}
                  className="capitalize"
                  onClick={() => {
                    setStatusFilter(st);
                    setPage(1);
                  }}
                >
                  {st}
                </Button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {txQuery.isLoading ? (
            <div className="h-40 animate-pulse rounded-xl bg-slate-100" />
          ) : !txQuery.data || txQuery.data.items.length === 0 ? (
            <p className="py-10 text-center text-sm text-slate-500">
              Your credit activity will appear here after you complete learning sessions.
            </p>
          ) : (
            <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
              {txQuery.data.items.map((tx) => (
                <div
                  key={tx.id}
                  className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="outline" className="uppercase text-[11px]">
                        {tx.transaction_type.replace(/_/g, " ")}
                      </Badge>
                      <Badge
                        variant={
                          tx.status === "completed"
                            ? "default"
                            : tx.status === "frozen"
                              ? "outline"
                              : "muted"
                        }
                        className={`uppercase text-[11px] ${
                          tx.status === "frozen" ? "border-rose-300 text-rose-700 bg-rose-50" : ""
                        }`}
                      >
                        {tx.status}
                      </Badge>
                    </div>
                    <p className="text-sm font-medium text-navy-900">{tx.description}</p>
                    {tx.reason && <p className="text-xs text-slate-600">Reason: {tx.reason}</p>}
                    <p className="text-[11px] text-slate-400">
                      Tx: {tx.id.slice(0, 8)} ·{" "}
                      {tx.reference_session_id
                        ? `Session: ${tx.reference_session_id.slice(0, 8)} · `
                        : ""}
                      {new Date(tx.created_at).toLocaleString()}
                    </p>
                  </div>

                  <div className="text-left sm:text-right shrink-0">
                    <p
                      className={`font-display text-lg font-bold ${
                        tx.balance_delta > 0
                          ? "text-emerald-700"
                          : tx.balance_delta < 0
                            ? "text-amber-700"
                            : "text-navy-900"
                      }`}
                    >
                      {tx.balance_delta > 0
                        ? `+${tx.balance_delta}`
                        : tx.balance_delta < 0
                          ? tx.balance_delta
                          : `${tx.amount} settled`}
                    </p>
                    <p className="text-xs text-slate-500">
                      Available: {tx.balance_after} · Held: {tx.held_after}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {txQuery.data && txQuery.data.total_pages > 1 && (
            <div className="mt-4 flex items-center justify-between">
              <p className="text-xs text-slate-600">
                Page {txQuery.data.page} of {txQuery.data.total_pages}
              </p>
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page >= txQuery.data.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
