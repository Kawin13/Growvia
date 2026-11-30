import { useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Loader2, MailCheck } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { z } from "zod";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";
import type { UserPublic } from "@/types/api";

const resendSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
});

const inFlightVerifyExchanges = new Map<string, Promise<string | null>>();

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token");
  const code = searchParams.get("code");
  const { setUser, refreshSession } = useAuth();
  const [verifiedEmail, setVerifiedEmail] = useState<string | null>(null);
  const [verifyError, setVerifyError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(Boolean(token || code));

  useEffect(() => {
    const supabase = getSupabaseClient();
    if (isSupabaseConfigured && supabase && code) {
      let active = true;
      setVerifying(true);
      const run = async () => {
        const { data: existing } = await supabase.auth.getSession();
        let exchangeErrMsg: string | null = null;
        if (!existing.session) {
          let pending = inFlightVerifyExchanges.get(code);
          if (!pending) {
            pending = supabase.auth
              .exchangeCodeForSession(code)
              .then(({ error }) => (error ? error.message : null))
              .finally(() => {
                inFlightVerifyExchanges.delete(code);
              });
            inFlightVerifyExchanges.set(code, pending);
          }
          exchangeErrMsg = await pending;
        }
        const profile = await refreshSession();
        if (!active) return;
        if (profile) {
          setVerifiedEmail(profile.email);
        } else if (exchangeErrMsg) {
          setVerifyError(exchangeErrMsg);
        }
      };
      void run().finally(() => {
        if (active) setVerifying(false);
      });
      return () => {
        active = false;
      };
    }

    if (!token) return;
    let active = true;
    setVerifying(true);
    apiClient
      .post<UserPublic>("/auth/verify-email", { token })
      .then((res) => {
        if (!active) return;
        setVerifiedEmail(res.data.email);
        setUser(res.data);
      })
      .catch((err) => {
        if (!active) return;
        setVerifyError(
          err instanceof ApiClientError ? err.message : "Email verification failed."
        );
      })
      .finally(() => {
        if (active) setVerifying(false);
      });
    return () => {
      active = false;
    };
  }, [token, code, setUser, refreshSession]);

  const form = useForm<{ email: string }>({
    resolver: zodResolver(resendSchema),
    defaultValues: { email: "" },
  });

  const resendMutation = useMutation({
    mutationFn: async (vals: { email: string }) => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { error } = await supabase.auth.resend({
          type: "signup",
          email: vals.email,
          options: { emailRedirectTo: `${window.location.origin}/verify-email` },
        });
        if (error) {
          throw new ApiClientError(error.message, 400, "RESEND_FAILED");
        }
        return { message: "If an unverified account exists, a verification link has been sent." };
      }

      const res = await apiClient.post<{ message: string }>("/auth/verify-email/resend", vals);
      return res.data;
    },
  });

  return (
    <div className="mx-auto flex min-h-[calc(100vh-12rem)] max-w-md items-center px-4 py-12 sm:px-6">
      <Card className="w-full shadow-md">
        <CardHeader className="space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
            <MailCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <CardTitle className="text-2xl">Email Verification</CardTitle>
          <CardDescription>
            Confirm your email address to secure your Growvia account.
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          {verifying && (
            <div className="flex items-center gap-2 text-sm text-slate-600">
              <Loader2 className="h-4 w-4 animate-spin text-emerald-600" aria-hidden="true" />
              Verifying your email token...
            </div>
          )}

          {verifiedEmail && (
            <Alert variant="success">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                Email <strong>{verifiedEmail}</strong> verified successfully.{" "}
                <Link to="/dashboard" className="font-semibold underline">
                  Continue to Dashboard
                </Link>
              </div>
            </Alert>
          )}

          {verifyError && (
            <Alert variant="destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{verifyError}</span>
            </Alert>
          )}

          {!verifiedEmail && (
            <form
              onSubmit={form.handleSubmit((vals) => resendMutation.mutate(vals))}
              noValidate
              className="space-y-3 pt-2"
            >
              <div className="space-y-1.5">
                <Label htmlFor="resend-email">Need a fresh verification link?</Label>
                <Input
                  id="resend-email"
                  type="email"
                  placeholder="you@college.ac.in"
                  {...form.register("email")}
                />
                {form.formState.errors.email && (
                  <p className="text-xs font-medium text-red-600">
                    {form.formState.errors.email.message}
                  </p>
                )}
              </div>
              <Button type="submit" className="w-full" disabled={resendMutation.isPending}>
                {resendMutation.isPending ? "Sending..." : "Send Verification Link"}
              </Button>
              {resendMutation.data && (
                <Alert variant="success">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{resendMutation.data.message}</span>
                </Alert>
              )}
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
