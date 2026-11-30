import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { AlertCircle, ArrowRight, CheckCircle2, Link2, Lock } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { z } from "zod";

import { GoogleSignInButton } from "@/components/common/GoogleSignInButton";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";
import type { AuthTokenResponse } from "@/types/api";

const signInSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

const confirmLinkSchema = z.object({
  password: z.string().min(1, "Enter your existing account password to confirm."),
});

type SignInFormValues = z.infer<typeof signInSchema>;
type ConfirmLinkValues = z.infer<typeof confirmLinkSchema>;

export function SignInPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const { setSession, refreshSession, isAuthenticated, user } = useAuth();
  const [oauthUiError, setOauthUiError] = useState<string | null>(null);

  const oauthError = oauthUiError || searchParams.get("oauth_error");
  const linkToken = searchParams.get("link_token");
  const redirectTarget =
    (location.state as { from?: string } | null)?.from || "/dashboard";

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SignInFormValues>({
    resolver: zodResolver(signInSchema),
    defaultValues: { email: "", password: "" },
  });

  const linkForm = useForm<ConfirmLinkValues>({
    resolver: zodResolver(confirmLinkSchema),
    defaultValues: { password: "" },
  });

  const loginMutation = useMutation({
    mutationFn: async (values: SignInFormValues) => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { error } = await supabase.auth.signInWithPassword({
          email: values.email,
          password: values.password,
        });
        if (error) {
          throw new ApiClientError(error.message, 401, "INVALID_CREDENTIALS");
        }
        const profile = await refreshSession();
        return { profile };
      }

      const response = await apiClient.post<AuthTokenResponse>("/auth/login", values);
      setSession(response.data);
      return { profile: response.data.user };
    },
    onSuccess: ({ profile }) => {
      const next = profile && !profile.onboarding_completed ? "/onboarding" : redirectTarget;
      navigate(next, { replace: true });
    },
  });

  const confirmLinkMutation = useMutation({
    mutationFn: async (values: ConfirmLinkValues) => {
      const response = await apiClient.post<AuthTokenResponse>("/auth/google/confirm-link", {
        link_token: linkToken,
        password: values.password,
      });
      return response.data;
    },
    onSuccess: (data) => {
      setSession(data);
      navigate(data.user.onboarding_completed ? "/dashboard" : "/onboarding", {
        replace: true,
      });
    },
  });

  const apiError =
    loginMutation.error instanceof ApiClientError
      ? loginMutation.error.message
      : loginMutation.error
        ? "Unable to sign in right now. Please try again."
        : null;

  const linkError =
    confirmLinkMutation.error instanceof ApiClientError
      ? confirmLinkMutation.error.message
      : confirmLinkMutation.error
        ? "Unable to verify password for linking."
        : null;

  if (linkToken) {
    return (
      <div className="mx-auto flex min-h-[calc(100vh-12rem)] max-w-md items-center px-4 py-12 sm:px-6">
        <Card className="w-full shadow-md">
          <CardHeader className="space-y-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
              <Link2 className="h-5 w-5" aria-hidden="true" />
            </div>
            <CardTitle className="text-2xl">Confirm Google account link</CardTitle>
            <CardDescription>
              An unverified password account already exists with your Google email. Enter your
              Growvia password to verify ownership and link Google sign-in securely.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {linkError && (
              <Alert variant="destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{linkError}</span>
              </Alert>
            )}
            <form
              onSubmit={linkForm.handleSubmit((vals) => confirmLinkMutation.mutate(vals))}
              noValidate
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="link-password">Existing Growvia password</Label>
                <Input
                  id="link-password"
                  type="password"
                  autoComplete="current-password"
                  {...linkForm.register("password")}
                />
                {linkForm.formState.errors.password && (
                  <p className="text-xs font-medium text-red-600">
                    {linkForm.formState.errors.password.message}
                  </p>
                )}
              </div>
              <Button type="submit" className="w-full" disabled={confirmLinkMutation.isPending}>
                {confirmLinkMutation.isPending ? "Linking..." : "Confirm & Sign In"}
              </Button>
            </form>
            <p className="text-center text-xs text-slate-500">
              <Link to="/sign-in" className="text-emerald-700 hover:underline">
                Cancel and return to sign in
              </Link>
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto flex min-h-[calc(100vh-12rem)] max-w-md items-center px-4 py-12 sm:px-6">
      <Card className="w-full shadow-md">
        <CardHeader className="space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <CardTitle className="text-2xl">Sign in to Growvia</CardTitle>
          <CardDescription>
            Access your student skill profile, peer sessions, and campus collaborations.
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-5">
          {isAuthenticated && user && (
            <Alert variant="success">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                Signed in as <strong>{user.full_name}</strong> (@{user.username}).{" "}
                <Link to="/dashboard" className="font-semibold underline">
                  Go to Dashboard
                </Link>
              </div>
            </Alert>
          )}

          {(oauthError || apiError) && (
            <Alert variant="destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{oauthError || apiError}</span>
            </Alert>
          )}

          <GoogleSignInButton onError={setOauthUiError} />

          <div className="relative flex items-center py-1">
            <Separator className="flex-1" />
            <span className="px-3 text-xs font-medium uppercase tracking-wider text-slate-400">
              or with email
            </span>
            <Separator className="flex-1" />
          </div>

          <form
            onSubmit={handleSubmit((vals) => loginMutation.mutate(vals))}
            noValidate
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="signin-email">Email address</Label>
              <Input
                id="signin-email"
                type="email"
                autoComplete="email"
                placeholder="you@college.ac.in"
                aria-invalid={Boolean(errors.email)}
                {...register("email")}
              />
              {errors.email && (
                <p className="text-xs font-medium text-red-600">{errors.email.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label htmlFor="signin-password">Password</Label>
                <Link
                  to="/forgot-password"
                  className="text-xs font-medium text-emerald-700 hover:underline"
                >
                  Forgot password?
                </Link>
              </div>
              <Input
                id="signin-password"
                type="password"
                autoComplete="current-password"
                placeholder="Enter your password"
                aria-invalid={Boolean(errors.password)}
                {...register("password")}
              />
              {errors.password && (
                <p className="text-xs font-medium text-red-600">{errors.password.message}</p>
              )}
            </div>

            <Button type="submit" className="w-full" disabled={loginMutation.isPending}>
              {loginMutation.isPending ? "Signing in..." : "Sign In"}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </form>

          <p className="text-center text-sm text-slate-600">
            New to Growvia?{" "}
            <Link to="/register" className="font-semibold text-emerald-700 hover:underline">
              Create your student account
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
