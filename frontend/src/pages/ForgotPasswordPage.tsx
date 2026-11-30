import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, KeyRound } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { z } from "zod";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiClient } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";

const forgotSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
});

export function ForgotPasswordPage() {
  const form = useForm<{ email: string }>({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: "" },
  });

  const mutation = useMutation({
    mutationFn: async (vals: { email: string }) => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { error } = await supabase.auth.resetPasswordForEmail(vals.email, {
          redirectTo: `${window.location.origin}/reset-password`,
        });
        if (error) {
          throw new ApiClientError(error.message, 400, "RESET_REQUEST_FAILED");
        }
        return {
          message:
            "If an account exists for that email, a password reset link has been sent.",
        };
      }

      const res = await apiClient.post<{ message: string }>("/auth/forgot-password", vals);
      return res.data;
    },
  });

  const apiError =
    mutation.error instanceof ApiClientError ? mutation.error.message : null;

  return (
    <div className="mx-auto flex min-h-[calc(100vh-12rem)] max-w-md items-center px-4 py-12 sm:px-6">
      <Card className="w-full shadow-md">
        <CardHeader className="space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900 text-emerald-400">
            <KeyRound className="h-5 w-5" aria-hidden="true" />
          </div>
          <CardTitle className="text-2xl">Reset your password</CardTitle>
          <CardDescription>
            Enter your account email and we will send a time-limited reset link if an account
            exists.
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          {apiError && (
            <Alert variant="destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{apiError}</span>
            </Alert>
          )}

          {mutation.data && (
            <Alert variant="success">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{mutation.data.message}</span>
            </Alert>
          )}

          <form
            onSubmit={form.handleSubmit((vals) => mutation.mutate(vals))}
            noValidate
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="forgot-email">Email address</Label>
              <Input
                id="forgot-email"
                type="email"
                autoComplete="email"
                placeholder="you@college.ac.in"
                {...form.register("email")}
              />
              {form.formState.errors.email && (
                <p className="text-xs font-medium text-red-600">
                  {form.formState.errors.email.message}
                </p>
              )}
            </div>

            <Button type="submit" className="w-full" disabled={mutation.isPending}>
              {mutation.isPending ? "Sending reset link..." : "Send Reset Link"}
            </Button>
          </form>

          <p className="text-center text-sm text-slate-600">
            Remembered it?{" "}
            <Link to="/sign-in" className="font-semibold text-emerald-700 hover:underline">
              Back to Sign In
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
