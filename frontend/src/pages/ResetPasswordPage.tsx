import { useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, ShieldCheck } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { z } from "zod";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiClient } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";

const resetSchema = z
  .object({
    new_password: z
      .string()
      .min(10, "Password must be at least 10 characters.")
      .max(128),
    confirm_password: z.string(),
  })
  .refine((vals) => vals.new_password === vals.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  });

type ResetValues = z.infer<typeof resetSchema>;

const inFlightResetExchanges = new Map<string, Promise<string | null>>();

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";
  const code = searchParams.get("code") || "";
  const [supabaseReady, setSupabaseReady] = useState(false);
  const [recoveryError, setRecoveryError] = useState<string | null>(null);

  useEffect(() => {
    const supabase = getSupabaseClient();
    if (!isSupabaseConfigured || !supabase) return;

    let active = true;
    const prepare = async () => {
      const { data: existing } = await supabase.auth.getSession();
      if (!existing.session && code) {
        let pending = inFlightResetExchanges.get(code);
        if (!pending) {
          pending = supabase.auth
            .exchangeCodeForSession(code)
            .then(({ error }) => (error ? error.message : null))
            .finally(() => {
              inFlightResetExchanges.delete(code);
            });
          inFlightResetExchanges.set(code, pending);
        }
        const errMsg = await pending;
        if (errMsg && !errMsg.toLowerCase().includes("already")) {
          const { data: after } = await supabase.auth.getSession();
          if (!after.session && active) {
            setRecoveryError(errMsg);
            return;
          }
        }
      }
      const { data } = await supabase.auth.getSession();
      if (active && data.session) {
        setSupabaseReady(true);
      }
    };
    void prepare();
    return () => {
      active = false;
    };
  }, [code]);

  const form = useForm<ResetValues>({
    resolver: zodResolver(resetSchema),
    defaultValues: { new_password: "", confirm_password: "" },
  });

  const mutation = useMutation({
    mutationFn: async (vals: ResetValues) => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { error } = await supabase.auth.updateUser({
          password: vals.new_password,
        });
        if (error) {
          throw new ApiClientError(error.message, 400, "PASSWORD_RESET_FAILED");
        }
        await supabase.auth.signOut({ scope: "others" });
        return { message: "Password updated successfully. Other sessions were signed out." };
      }

      const res = await apiClient.post<{ message: string }>("/auth/reset-password", {
        token,
        new_password: vals.new_password,
      });
      return res.data;
    },
  });

  const canSubmit = isSupabaseConfigured ? supabaseReady : Boolean(token);
  const apiError =
    recoveryError ||
    (mutation.error instanceof ApiClientError
      ? mutation.error.message
      : mutation.error
        ? "Unable to reset password."
        : null);

  return (
    <div className="mx-auto flex min-h-[calc(100vh-12rem)] max-w-md items-center px-4 py-12 sm:px-6">
      <Card className="w-full shadow-md">
        <CardHeader className="space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <CardTitle className="text-2xl">Choose a new password</CardTitle>
          <CardDescription>
            Resetting your password secures your account and signs out other active sessions.
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          {!canSubmit && !recoveryError && (
            <Alert variant="destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Missing or expired password reset link.</span>
            </Alert>
          )}

          {apiError && (
            <Alert variant="destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{apiError}</span>
            </Alert>
          )}

          {mutation.data ? (
            <Alert variant="success">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                {mutation.data.message}{" "}
                <Link to="/sign-in" className="font-semibold underline">
                  Sign in now
                </Link>
              </div>
            </Alert>
          ) : (
            <form
              onSubmit={form.handleSubmit((vals) => mutation.mutate(vals))}
              noValidate
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="reset-new-pw">New password</Label>
                <Input
                  id="reset-new-pw"
                  type="password"
                  autoComplete="new-password"
                  placeholder="Minimum 10 characters"
                  {...form.register("new_password")}
                />
                {form.formState.errors.new_password && (
                  <p className="text-xs font-medium text-red-600">
                    {form.formState.errors.new_password.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="reset-confirm-pw">Confirm password</Label>
                <Input
                  id="reset-confirm-pw"
                  type="password"
                  autoComplete="new-password"
                  {...form.register("confirm_password")}
                />
                {form.formState.errors.confirm_password && (
                  <p className="text-xs font-medium text-red-600">
                    {form.formState.errors.confirm_password.message}
                  </p>
                )}
              </div>

              <Button type="submit" className="w-full" disabled={!canSubmit || mutation.isPending}>
                {mutation.isPending ? "Updating..." : "Update Password"}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
