import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, Settings, Shield, UserCheck } from "lucide-react";
import { Link, useLocation } from "react-router-dom";

import { EmptyState } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
import { TabBar } from "@/components/common/TabBar";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type { BlockedUserInfo, ProfileVisibility } from "@/types/api";

export function SettingsPage() {
  const { user, refreshSession } = useAuth();
  const location = useLocation();
  const queryClient = useQueryClient();

  const initialTab = location.pathname.includes("privacy") ? "privacy" : "account";
  const [activeTab, setActiveTab] = useState<"account" | "privacy">(initialTab);
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [preferredLanguage, setPreferredLanguage] = useState(user?.preferred_language ?? "English");
  const [visibility, setVisibility] = useState<ProfileVisibility>(
    user?.profile_visibility ?? "public"
  );
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const blocksQuery = useQuery({
    queryKey: ["users", "me", "blocks"],
    enabled: Boolean(user),
    queryFn: async () => {
      const res = await apiClient.get<BlockedUserInfo[]>("/users/me/blocks");
      return res.data;
    },
  });

  const saveAccountMutation = useMutation({
    mutationFn: async (payload: Record<string, unknown>) => {
      await apiClient.patch("/users/me", payload);
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setStatusMsg("Settings updated successfully.");
      await refreshSession();
    },
    onError: (err) => {
      setStatusMsg(null);
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not save settings.");
    },
  });

  const unblockMutation = useMutation({
    mutationFn: async (blockedId: string) => {
      await apiClient.delete(`/users/me/blocks/${blockedId}`);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["users", "me", "blocks"] });
    },
  });

  if (!user) return null;

  const handleAccountSubmit = (e: FormEvent) => {
    e.preventDefault();
    saveAccountMutation.mutate({
      full_name: fullName.trim() || user.full_name,
      preferred_language: preferredLanguage.trim() || "English",
    });
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <PageHeader
        title="Account & Privacy Settings"
        description="Manage your account preferences, profile visibility, blocked users, and active device security."
        breadcrumbs={[{ label: "Profile", to: `/u/${user.username}` }, { label: "Settings" }]}
        actions={
          <Button variant="outline" asChild>
            <Link to="/sessions">
              <Shield className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Security & Devices
            </Link>
          </Button>
        }
      />

      <TabBar
        tabs={[
          { id: "account", label: "Account Settings", icon: Settings },
          { id: "privacy", label: "Privacy & Blocks", icon: Lock },
        ]}
        activeTab={activeTab}
        onChange={(id) => setActiveTab(id as "account" | "privacy")}
      />

      {statusMsg && <Alert variant="success">{statusMsg}</Alert>}
      {errorMsg && <Alert variant="destructive">{errorMsg}</Alert>}

      {activeTab === "account" ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg text-navy-900">Account Details</CardTitle>
            <CardDescription>
              Keep your display name and preferred mentoring language up to date.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAccountSubmit} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="settings-email">Email (private)</Label>
                  <Input id="settings-email" value={user.email} disabled />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-username">Username</Label>
                  <Input id="settings-username" value={`@${user.username}`} disabled />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-fullname">Full Name</Label>
                  <Input
                    id="settings-fullname"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-language">Preferred Language</Label>
                  <Input
                    id="settings-language"
                    value={preferredLanguage}
                    onChange={(e) => setPreferredLanguage(e.target.value)}
                  />
                </div>
              </div>
              <div className="flex flex-wrap gap-2 pt-2">
                <Button type="submit" disabled={saveAccountMutation.isPending}>
                  {saveAccountMutation.isPending ? "Saving..." : "Save Account Settings"}
                </Button>
                <Button variant="outline" asChild>
                  <Link to="/profile/edit">Edit College & Skills</Link>
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg text-navy-900">Profile Visibility</CardTitle>
              <CardDescription>
                Control who can discover your profile and send learning requests.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5 max-w-sm">
                <Label htmlFor="settings-visibility">Visibility Mode</Label>
                <select
                  id="settings-visibility"
                  value={visibility}
                  onChange={(e) => setVisibility(e.target.value as ProfileVisibility)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  <option value="public">Public (All India)</option>
                  <option value="campus_only">Same College Only</option>
                  <option value="private">Private (Only Me)</option>
                </select>
              </div>
              <Button
                onClick={() => saveAccountMutation.mutate({ profile_visibility: visibility })}
                disabled={saveAccountMutation.isPending}
              >
                Save Privacy Setting
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg text-navy-900">Blocked Students</CardTitle>
              <CardDescription>
                Blocked users cannot message you or send learning requests.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {(blocksQuery.data ?? []).length === 0 ? (
                <EmptyState
                  icon={UserCheck}
                  title="No blocked accounts"
                  description="You have not blocked any students."
                />
              ) : (
                <div className="space-y-2">
                  {(blocksQuery.data ?? []).map((b) => (
                    <div
                      key={b.blocked_id}
                      className="flex items-center justify-between rounded-lg border border-slate-200 p-3"
                    >
                      <div className="text-sm">
                        <p className="font-semibold text-navy-900">
                          {b.full_name ?? b.username ?? b.blocked_id}
                        </p>
                        {b.username && <p className="text-xs text-slate-500">@{b.username}</p>}
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => unblockMutation.mutate(b.blocked_id)}
                        disabled={unblockMutation.isPending}
                      >
                        Unblock
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
