import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck, Mail, Settings } from "lucide-react";

import { COMMUNICATION_SUBNAV } from "@/app/layouts/navigation-config";
import { SectionSubnav } from "@/components/common/TabBar";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type { NotificationListResponse, NotificationPreferencePublic } from "@/types/api";

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const notificationsQuery = useQuery({
    queryKey: ["notifications", unreadOnly],
    queryFn: async () => {
      const qs = unreadOnly ? "?unread_only=true" : "";
      const res = await apiClient.get<NotificationListResponse>(`/notifications${qs}`);
      return res.data;
    },
  });

  const prefsQuery = useQuery({
    queryKey: ["notifications", "preferences"],
    queryFn: async () => {
      const res = await apiClient.get<NotificationPreferencePublic>("/notifications/preferences");
      return res.data;
    },
  });

  const markReadMutation = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/notifications/${id}/read`);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["notifications"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard", "daily"] });
    },
  });

  const markAllMutation = useMutation({
    mutationFn: async () => {
      await apiClient.post("/notifications/read-all");
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["notifications"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard", "daily"] });
    },
  });

  const updatePrefMutation = useMutation({
    mutationFn: async (patch: Partial<NotificationPreferencePublic>) => {
      await apiClient.put("/notifications/preferences", patch);
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setSuccessMsg("Notification preferences saved.");
      await queryClient.invalidateQueries({ queryKey: ["notifications", "preferences"] });
    },
    onError: (err) => {
      setSuccessMsg(null);
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Could not update preferences."
      );
    },
  });

  const prefs = prefsQuery.data;

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">
            Notification Centre
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Stay informed about messages, sessions, requests, challenges, and credits without noisy
            spam.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setUnreadOnly((v) => !v)}
          >
            {unreadOnly ? "Show All" : "Unread Only"}
          </Button>
          <Button
            type="button"
            size="sm"
            variant="navy"
            disabled={markAllMutation.isPending || (notificationsQuery.data?.unread_count ?? 0) === 0}
            onClick={() => markAllMutation.mutate()}
          >
            <CheckCheck className="h-4 w-4" aria-hidden="true" />
            Mark All Read
          </Button>
        </div>
      </div>

      <SectionSubnav items={COMMUNICATION_SUBNAV} ariaLabel="Communication sections" />

      {errorMsg && <Alert variant="destructive">{errorMsg}</Alert>}
      {successMsg && <Alert variant="success">{successMsg}</Alert>}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Bell className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              In-App Alerts ({notificationsQuery.data?.unread_count ?? 0} unread)
            </CardTitle>
            <CardDescription>Real workflow notifications stored in PostgreSQL.</CardDescription>
          </CardHeader>
          <CardContent>
            {!notificationsQuery.data || notificationsQuery.data.items.length === 0 ? (
              <p className="text-sm text-slate-500 py-6 text-center">
                No notifications to display.
              </p>
            ) : (
              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {notificationsQuery.data.items.map((n) => (
                  <div
                    key={n.id}
                    className={`flex items-start justify-between gap-3 p-3.5 text-sm ${
                      n.is_read ? "bg-white" : "bg-emerald-50/40"
                    }`}
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-navy-900">{n.title}</span>
                        {!n.is_read && <Badge variant="default">Unread</Badge>}
                      </div>
                      <p className="text-xs text-slate-700">{n.body}</p>
                      <p className="text-[11px] text-slate-400">
                        {new Date(n.created_at).toLocaleString()}
                      </p>
                    </div>
                    {!n.is_read && (
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => markReadMutation.mutate(n.id)}
                      >
                        Mark Read
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Settings className="h-4 w-4 text-navy-700" aria-hidden="true" />
              Notification Preferences
            </CardTitle>
            <CardDescription>Control which categories trigger in-app alerts.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {prefs && (
              <>
                {(
                  [
                    ["in_app_messages", "New Direct & Session Messages"],
                    ["in_app_sessions", "Session Updates & Reviews"],
                    ["in_app_requests", "Quick Help & Learning Requests"],
                    ["in_app_challenges", "Skill Challenge Evaluations & Badges"],
                    ["in_app_credits", "Credit Wallet Transactions"],
                  ] as const
                ).map(([field, label]) => (
                  <label
                    key={field}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 cursor-pointer"
                  >
                    <span className="text-xs font-medium text-slate-700">{label}</span>
                    <input
                      type="checkbox"
                      checked={prefs[field]}
                      onChange={(e) =>
                        updatePrefMutation.mutate({ [field]: e.target.checked })
                      }
                    />
                  </label>
                ))}

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-navy-900">
                      <Mail className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
                      Email Notifications
                    </span>
                    <Badge variant={prefs.email_provider_configured ? "default" : "muted"}>
                      {prefs.email_provider_configured ? "SMTP Ready" : "Not Configured"}
                    </Badge>
                  </div>
                  <label className="flex items-center justify-between gap-2 text-xs text-slate-600">
                    <span>Receive email digests</span>
                    <input
                      type="checkbox"
                      disabled={!prefs.email_provider_configured}
                      checked={prefs.email_notifications_enabled}
                      onChange={(e) =>
                        updatePrefMutation.mutate({
                          email_notifications_enabled: e.target.checked,
                        })
                      }
                    />
                  </label>
                  {!prefs.email_provider_configured && (
                    <p className="text-[11px] text-slate-500">
                      Email delivery will unlock once an SMTP provider is configured on the server.
                    </p>
                  )}
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
