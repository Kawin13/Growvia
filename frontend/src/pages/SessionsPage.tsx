import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, KeyRound, Laptop, Link2, Trash2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { useSearchParams } from "react-router-dom";
import { z } from "zod";

import { GoogleSignInButton } from "@/components/common/GoogleSignInButton";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";
import type { SessionInfo, UserPublic } from "@/types/api";

const changePwSchema = z.object({
  current_password: z.string().optional(),
  new_password: z.string().min(10, "New password must be at least 10 characters.").max(128),
});

export function SessionsPage() {
  const { user, setUser, refreshSession } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const justLinked = searchParams.get("google_linked") === "1";

  const sessionsQuery = useQuery({
    queryKey: ["auth", "sessions"],
    queryFn: async () => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { data } = await supabase.auth.getSession();
        if (!data.session) return [];
        return [
          {
            id: data.session.user.id,
            user_agent: "Current Supabase Auth Session",
            ip_address: "Managed by Supabase Auth",
            created_at: data.session.user.last_sign_in_at || data.session.user.created_at,
            expires_at: new Date((data.session.expires_at ?? 0) * 1000).toISOString(),
            is_current: true,
          } satisfies SessionInfo,
        ];
      }

      const res = await apiClient.get<SessionInfo[]>("/auth/sessions");
      return res.data;
    },
  });

  const revokeMutation = useMutation({
    mutationFn: async (sessionId: string) => {
      await apiClient.delete(`/auth/sessions/${sessionId}`);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["auth", "sessions"] });
    },
  });

  const revokeOthersMutation = useMutation({
    mutationFn: async () => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { error } = await supabase.auth.signOut({ scope: "others" });
        if (error) throw new ApiClientError(error.message, 400, "SIGN_OUT_OTHERS_FAILED");
        return { message: "Signed out all other active devices." };
      }

      const res = await apiClient.post<{ message: string }>("/auth/sessions/revoke-others");
      return res.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["auth", "sessions"] });
    },
  });

  const linkGoogleMutation = useMutation({
    mutationFn: async () => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { data, error } = await supabase.auth.linkIdentity({
          provider: "google",
          options: {
            redirectTo: `${window.location.origin}/sessions?google_linked=1`,
          },
        });
        if (error) throw new ApiClientError(error.message, 400, "GOOGLE_LINK_FAILED");
        return data.url;
      }

      const res = await apiClient.post<{ authorization_url: string }>("/auth/google/link-url");
      return res.data.authorization_url;
    },
    onSuccess: (url) => {
      if (url) window.location.assign(url);
    },
  });

  const unlinkGoogleMutation = useMutation({
    mutationFn: async () => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { data: identitiesData, error: idErr } = await supabase.auth.getUserIdentities();
        if (idErr) throw new ApiClientError(idErr.message, 400, "IDENTITY_LOOKUP_FAILED");
        const googleIdentity = identitiesData?.identities.find((id) => id.provider === "google");
        if (!googleIdentity) {
          throw new ApiClientError("Google identity is not linked.", 404, "NOT_FOUND");
        }
        const { error } = await supabase.auth.unlinkIdentity(googleIdentity);
        if (error) throw new ApiClientError(error.message, 400, "UNLINK_FAILED");
        return await refreshSession();
      }

      const res = await apiClient.delete<UserPublic>("/auth/google/unlink");
      return res.data;
    },
    onSuccess: (updated) => {
      if (updated) setUser(updated);
    },
  });

  const pwForm = useForm<{ current_password?: string; new_password: string }>({
    resolver: zodResolver(changePwSchema),
    defaultValues: { current_password: "", new_password: "" },
  });

  const changePwMutation = useMutation({
    mutationFn: async (vals: { current_password?: string; new_password: string }) => {
      const supabase = getSupabaseClient();
      if (isSupabaseConfigured && supabase) {
        const { error } = await supabase.auth.updateUser({
          password: vals.new_password,
        });
        if (error) throw new ApiClientError(error.message, 400, "PASSWORD_UPDATE_FAILED");
        return { message: "Password updated successfully." };
      }

      const res = await apiClient.post<{ message: string }>("/auth/change-password", {
        current_password: vals.current_password || null,
        new_password: vals.new_password,
      });
      return res.data;
    },
    onSuccess: async () => {
      pwForm.reset();
      await refreshSession();
    },
  });

  const googleError =
    unlinkGoogleMutation.error instanceof ApiClientError
      ? unlinkGoogleMutation.error.message
      : linkGoogleMutation.error instanceof ApiClientError
        ? linkGoogleMutation.error.message
        : null;

  const pwError =
    changePwMutation.error instanceof ApiClientError
      ? changePwMutation.error.message
      : null;

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <div>
        <h1 className="font-display text-3xl font-extrabold text-navy-900">
          Security & Session Management
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage your active devices, linked Google identity, and password credentials.
        </p>
      </div>

      {justLinked && (
        <Alert variant="success">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Your Google account is now securely linked to your Growvia profile.</span>
        </Alert>
      )}

      {revokeOthersMutation.data && (
        <Alert variant="success">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{revokeOthersMutation.data.message}</span>
        </Alert>
      )}

      {/* Active Sessions */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Laptop className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              Active Sessions
            </CardTitle>
            <CardDescription>
              Sessions are protected via short-lived access tokens and refresh rotation.
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            disabled={revokeOthersMutation.isPending}
            onClick={() => revokeOthersMutation.mutate()}
          >
            Sign Out Other Devices
          </Button>
        </CardHeader>
        <CardContent className="space-y-3">
          {sessionsQuery.isLoading && (
            <p className="text-sm text-slate-500">Loading active sessions...</p>
          )}
          {sessionsQuery.data?.map((session) => (
            <div
              key={session.id}
              className="flex flex-col justify-between gap-3 rounded-lg border border-slate-200 p-4 sm:flex-row sm:items-center"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-navy-900">
                    {session.user_agent || "Browser Session"}
                  </span>
                  {session.is_current && <Badge>Current</Badge>}
                </div>
                <p className="text-xs text-slate-500">
                  {session.ip_address || "Unknown"} · Active since{" "}
                  {new Date(session.created_at).toLocaleString()}
                </p>
              </div>
              {!session.is_current && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-red-600 hover:bg-red-50 hover:text-red-700"
                  disabled={revokeMutation.isPending}
                  onClick={() => revokeMutation.mutate(session.id)}
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                  Revoke
                </Button>
              )}
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Google Account Linking */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Link2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              Google Account
            </CardTitle>
            <CardDescription>
              Connect or disconnect your Google identity using verified OIDC claims.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {googleError && (
              <Alert variant="destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{googleError}</span>
              </Alert>
            )}
            {user?.google_linked ? (
              <div className="space-y-3">
                <Badge>Connected to Google</Badge>
                <p className="text-xs text-slate-600">
                  You can sign in with Google anytime. Unlinking requires another login method.
                </p>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={unlinkGoogleMutation.isPending}
                  onClick={() => unlinkGoogleMutation.mutate()}
                >
                  {unlinkGoogleMutation.isPending ? "Unlinking..." : "Unlink Google Account"}
                </Button>
              </div>
            ) : (
              <GoogleSignInButton
                label="Link Google Account"
                disabled={linkGoogleMutation.isPending}
                onClick={() => linkGoogleMutation.mutate()}
              />
            )}
          </CardContent>
        </Card>

        {/* Password Update / Setup */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <KeyRound className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              {user?.has_password ? "Change Password" : "Set Local Password"}
            </CardTitle>
            <CardDescription>
              Update your account password securely.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {pwError && (
              <Alert variant="destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{pwError}</span>
              </Alert>
            )}
            {changePwMutation.data && (
              <Alert variant="success">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{changePwMutation.data.message}</span>
              </Alert>
            )}
            <form
              onSubmit={pwForm.handleSubmit((vals) => changePwMutation.mutate(vals))}
              noValidate
              className="space-y-3"
            >
              {user?.has_password && !isSupabaseConfigured && (
                <div className="space-y-1.5">
                  <Label htmlFor="sec-cur-pw">Current password</Label>
                  <Input
                    id="sec-cur-pw"
                    type="password"
                    {...pwForm.register("current_password")}
                  />
                </div>
              )}
              <div className="space-y-1.5">
                <Label htmlFor="sec-new-pw">New password</Label>
                <Input
                  id="sec-new-pw"
                  type="password"
                  placeholder="Minimum 10 characters"
                  {...pwForm.register("new_password")}
                />
                {pwForm.formState.errors.new_password && (
                  <p className="text-xs font-medium text-red-600">
                    {pwForm.formState.errors.new_password.message}
                  </p>
                )}
              </div>
              <Button type="submit" className="w-full" disabled={changePwMutation.isPending}>
                {changePwMutation.isPending ? "Saving..." : "Save Password"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
