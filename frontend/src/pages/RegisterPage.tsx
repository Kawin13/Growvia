import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { AlertCircle, ArrowRight, CheckCircle2, UserPlus } from "lucide-react";
import { Controller, useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";

import { GoogleSignInButton } from "@/components/common/GoogleSignInButton";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";
import type { AuthTokenResponse } from "@/types/api";

const registerSchema = z.object({
  full_name: z.string().trim().min(2, "Full name must be at least 2 characters.").max(120),
  username: z
    .string()
    .trim()
    .toLowerCase()
    .regex(
      /^[a-z0-9_]{3,40}$/,
      "Use 3–40 lowercase letters, numbers, or underscores."
    ),
  email: z.string().trim().email("Enter a valid email address."),
  college_name: z.string().trim().max(200).optional(),
  password: z
    .string()
    .min(10, "Password must be at least 10 characters.")
    .max(128, "Password must be 128 characters or fewer."),
  accept_terms: z.boolean().refine((val) => val, {
    message: "You must accept the Terms & Conditions and Privacy Policy.",
  }),
});

type RegisterFormValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const navigate = useNavigate();
  const { setSession, refreshSession } = useAuth();
  const [oauthUiError, setOauthUiError] = useState<string | null>(null);
  const [confirmationEmail, setConfirmationEmail] = useState<string | null>(null);

  const {
    register,
    control,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      full_name: "",
      username: "",
      email: "",
      college_name: "",
      password: "",
      accept_terms: false,
    },
  });

  const registerMutation = useMutation({
    mutationFn: async (values: RegisterFormValues) => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { data, error } = await supabase.auth.signUp({
          email: values.email,
          password: values.password,
          options: {
            emailRedirectTo: `${window.location.origin}/verify-email`,
            data: {
              full_name: values.full_name,
              username: values.username,
              college_name: values.college_name || null,
            },
          },
        });
        if (error) {
          throw new ApiClientError(error.message, 400, "REGISTRATION_FAILED");
        }
        if (data.session) {
          await refreshSession();
          return { requiresEmailConfirmation: false, email: values.email };
        }
        return { requiresEmailConfirmation: true, email: values.email };
      }

      const payload = {
        full_name: values.full_name,
        username: values.username,
        email: values.email,
        password: values.password,
        college_name: values.college_name ? values.college_name : null,
      };
      const response = await apiClient.post<AuthTokenResponse>("/auth/register", payload);
      setSession(response.data);
      return { requiresEmailConfirmation: false, email: values.email };
    },
    onSuccess: (result) => {
      if (result.requiresEmailConfirmation) {
        setConfirmationEmail(result.email);
      } else {
        navigate("/onboarding", { replace: true });
      }
    },
  });

  const apiError =
    oauthUiError ||
    (registerMutation.error instanceof ApiClientError
      ? registerMutation.error.message
      : registerMutation.error
        ? "Unable to create account right now. Please try again."
        : null);

  return (
    <div className="mx-auto flex min-h-[calc(100vh-12rem)] max-w-lg items-center px-4 py-12 sm:px-6">
      <Card className="w-full shadow-md">
        <CardHeader className="space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900 text-emerald-400">
            <UserPlus className="h-5 w-5" aria-hidden="true" />
          </div>
          <CardTitle className="text-2xl">Create your Growvia account</CardTitle>
          <CardDescription>
            Join students across Indian colleges to share skills, learn from peers, and evolve your
            career.
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-5">
          {confirmationEmail && (
            <Alert variant="success">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                Account created! Check <strong>{confirmationEmail}</strong> for your verification
                link before signing in.
              </div>
            </Alert>
          )}

          {apiError && (
            <Alert variant="destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{apiError}</span>
            </Alert>
          )}

          <GoogleSignInButton label="Continue with Google" onError={setOauthUiError} />

          <div className="relative flex items-center py-1">
            <Separator className="flex-1" />
            <span className="px-3 text-xs font-medium uppercase tracking-wider text-slate-400">
              or register with email
            </span>
            <Separator className="flex-1" />
          </div>

          <form
            onSubmit={handleSubmit((vals) => registerMutation.mutate(vals))}
            noValidate
            className="space-y-4"
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="reg-fullname">Full name</Label>
                <Input
                  id="reg-fullname"
                  placeholder="Aarav Sharma"
                  autoComplete="name"
                  aria-invalid={Boolean(errors.full_name)}
                  {...register("full_name")}
                />
                {errors.full_name && (
                  <p className="text-xs font-medium text-red-600">{errors.full_name.message}</p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="reg-username">Username</Label>
                <Input
                  id="reg-username"
                  placeholder="aarav_dev"
                  autoComplete="username"
                  aria-invalid={Boolean(errors.username)}
                  {...register("username")}
                />
                {errors.username && (
                  <p className="text-xs font-medium text-red-600">{errors.username.message}</p>
                )}
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="reg-email">Email address</Label>
              <Input
                id="reg-email"
                type="email"
                placeholder="you@college.ac.in"
                autoComplete="email"
                aria-invalid={Boolean(errors.email)}
                {...register("email")}
              />
              {errors.email && (
                <p className="text-xs font-medium text-red-600">{errors.email.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="reg-college">College / University (optional)</Label>
              <Input
                id="reg-college"
                placeholder="e.g., NIT Trichy, Anna University, IIT Madras"
                {...register("college_name")}
              />
              {errors.college_name && (
                <p className="text-xs font-medium text-red-600">{errors.college_name.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="reg-password">Password</Label>
              <Input
                id="reg-password"
                type="password"
                placeholder="Minimum 10 characters"
                autoComplete="new-password"
                aria-invalid={Boolean(errors.password)}
                {...register("password")}
              />
              {errors.password && (
                <p className="text-xs font-medium text-red-600">{errors.password.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <div className="flex items-start gap-2.5">
                <Controller
                  name="accept_terms"
                  control={control}
                  render={({ field }) => (
                    <Checkbox
                      id="reg-terms"
                      checked={field.value}
                      onCheckedChange={(checked) => field.onChange(Boolean(checked))}
                    />
                  )}
                />
                <Label
                  htmlFor="reg-terms"
                  className="text-xs font-normal leading-relaxed text-slate-600"
                >
                  I agree to the{" "}
                  <Link to="/terms" className="font-semibold text-emerald-700 hover:underline">
                    Terms & Conditions
                  </Link>{" "}
                  and{" "}
                  <Link to="/privacy" className="font-semibold text-emerald-700 hover:underline">
                    Privacy Policy
                  </Link>
                  .
                </Label>
              </div>
              {errors.accept_terms && (
                <p className="text-xs font-medium text-red-600">{errors.accept_terms.message}</p>
              )}
            </div>

            <Button type="submit" className="w-full" disabled={registerMutation.isPending}>
              {registerMutation.isPending ? "Creating account..." : "Create Student Account"}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </form>

          <p className="text-center text-sm text-slate-600">
            Already registered?{" "}
            <Link to="/sign-in" className="font-semibold text-emerald-700 hover:underline">
              Sign in instead
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
