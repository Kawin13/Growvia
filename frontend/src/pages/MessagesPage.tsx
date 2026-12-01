import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Ban,
  CheckCheck,
  Download,
  Flag,
  MessageSquare,
  Paperclip,
  Send,
  Wifi,
  WifiOff,
} from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { COMMUNICATION_SUBNAV } from "@/app/layouts/navigation-config";
import { SectionSubnav } from "@/components/common/TabBar";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient, ensureAccessToken } from "@/lib/api-client";
import type {
  ChatAttachmentPublic,
  ConversationPublic,
  MessagePublic,
  PaginatedResponse,
} from "@/types/api";

function buildWebSocketUrl(conversationId: string, token: string): string {
  const apiBase = (import.meta.env.VITE_API_BASE_URL || "/api/v1").trim().replace(/\/+$/, "");
  if (apiBase.startsWith("http://") || apiBase.startsWith("https://")) {
    const normalized = apiBase.endsWith("/api/v1") ? apiBase : `${apiBase}/api/v1`;
    const parsed = new URL(normalized);
    const wsProto = parsed.protocol === "https:" ? "wss:" : "ws:";
    const basePath = parsed.pathname.replace(/\/$/, "");
    return `${wsProto}//${parsed.host}${basePath}/messages/ws/${conversationId}?token=${encodeURIComponent(token)}`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/api/v1/messages/ws/${conversationId}?token=${encodeURIComponent(token)}`;
}

export function MessagesPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const paramConv = searchParams.get("conversation");
  const [selectedConvId, setSelectedConvId] = useState<string | null>(paramConv);
  const [liveMessages, setLiveMessages] = useState<MessagePublic[]>([]);
  const [wsConnected, setWsConnected] = useState(false);
  const [draftBody, setDraftBody] = useState("");
  const [pendingAttachment, setPendingAttachment] = useState<ChatAttachmentPublic | null>(null);
  const [chatError, setChatError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);

  const conversationsQuery = useQuery({
    queryKey: ["messages", "conversations"],
    queryFn: async () => {
      const res = await apiClient.get<ConversationPublic[]>("/messages/conversations");
      return res.data;
    },
  });

  const activeConvId = selectedConvId || conversationsQuery.data?.[0]?.id || null;
  const activeConversation = conversationsQuery.data?.find((c) => c.id === activeConvId) ?? null;

  const historyQuery = useQuery({
    queryKey: ["messages", "history", activeConvId],
    enabled: Boolean(activeConvId),
    queryFn: async () => {
      const res = await apiClient.get<PaginatedResponse<MessagePublic>>(
        `/messages/conversations/${activeConvId}/messages`,
        { params: { page_size: 100 } }
      );
      return res.data.items;
    },
  });

  useEffect(() => {
    if (historyQuery.data) {
      setLiveMessages(historyQuery.data);
    }
  }, [historyQuery.data]);

  // Real-time FastAPI WebSocket connection for the active conversation
  useEffect(() => {
    if (!activeConvId) return;
    let cancelled = false;
    let activeSocket: WebSocket | null = null;

    void ensureAccessToken().then((token) => {
      if (cancelled || !token) return;
      const ws = new WebSocket(buildWebSocketUrl(activeConvId, token));
      activeSocket = ws;
      wsRef.current = ws;

      ws.onopen = () => {
        setWsConnected(true);
        setChatError(null);
        ws.send(JSON.stringify({ type: "read" }));
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data as string);
          if (data.type === "message" && data.message) {
            const incoming = data.message as MessagePublic;
            setLiveMessages((prev) =>
              prev.some((m) => m.id === incoming.id) ? prev : [...prev, incoming]
            );
            if (incoming.sender_id !== user?.id && ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({ type: "read" }));
            }
            void queryClient.invalidateQueries({ queryKey: ["messages", "conversations"] });
          } else if (data.type === "read") {
            setLiveMessages((prev) =>
              prev.map((m) =>
                m.sender_id !== data.reader_id
                  ? { ...m, is_read: true, read_at: data.read_at }
                  : m
              )
            );
          } else if (data.type === "error") {
            setChatError(data.message || "Message delivery failed.");
          }
        } catch {
          // Ignore malformed frame
        }
      };

      ws.onclose = () => {
        setWsConnected(false);
      };
    });

    return () => {
      cancelled = true;
      wsRef.current = null;
      activeSocket?.close();
    };
  }, [activeConvId, queryClient, user?.id]);

  const uploadMutation = useMutation({
    mutationFn: async (file: File) => {
      if (!activeConvId) throw new Error("No active conversation");
      const formData = new FormData();
      formData.append("file", file);
      const res = await apiClient.post<ChatAttachmentPublic>(
        `/messages/conversations/${activeConvId}/attachments`,
        formData,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      return res.data;
    },
    onSuccess: (att) => {
      setChatError(null);
      setPendingAttachment(att);
    },
    onError: (err) => {
      setChatError(err instanceof ApiClientError ? err.message : "Attachment rejected.");
    },
  });

  const restFallbackSend = useMutation({
    mutationFn: async () => {
      if (!activeConvId) return;
      await apiClient.post(`/messages/conversations/${activeConvId}/messages`, {
        body: draftBody.trim(),
        attachment_id: pendingAttachment?.id ?? null,
      });
    },
    onSuccess: async () => {
      setDraftBody("");
      setPendingAttachment(null);
      setChatError(null);
      await queryClient.invalidateQueries({ queryKey: ["messages", "history", activeConvId] });
      await queryClient.invalidateQueries({ queryKey: ["messages", "conversations"] });
    },
    onError: (err) => {
      setChatError(err instanceof ApiClientError ? err.message : "Failed to send message.");
    },
  });

  const blockMutation = useMutation({
    mutationFn: async (peerId: string) => {
      await apiClient.post(`/users/${peerId}/block`);
    },
    onSuccess: async () => {
      setSelectedConvId(null);
      await queryClient.invalidateQueries({ queryKey: ["messages", "conversations"] });
      navigate("/discover");
    },
  });

  const handleFilePick = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setChatError("Attachment must be 5 MB or smaller.");
      return;
    }
    uploadMutation.mutate(file);
    e.target.value = "";
  };

  const handleSend = (e: FormEvent) => {
    e.preventDefault();
    if (!activeConvId || (!draftBody.trim() && !pendingAttachment)) return;

    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(
        JSON.stringify({
          type: "message",
          body: draftBody.trim(),
          attachment_id: pendingAttachment?.id ?? null,
        })
      );
      setDraftBody("");
      setPendingAttachment(null);
      setChatError(null);
      return;
    }

    restFallbackSend.mutate();
  };

  const handleDownloadAttachment = async (attUrl: string, filename: string) => {
    try {
      const normalized = attUrl.replace(/^\/api\/v1/, "");
      const res = await apiClient.get<Blob>(normalized, { responseType: "blob" });
      const blobUrl = URL.createObjectURL(res.data);
      const anchor = document.createElement("a");
      anchor.href = blobUrl;
      anchor.download = filename;
      anchor.click();
      URL.revokeObjectURL(blobUrl);
    } catch {
      setChatError("Could not download attachment.");
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-navy-900">Messages</h1>
          <p className="text-sm text-slate-600">
            Use Messages to discuss learning requirements, share information and coordinate your sessions.
          </p>
        </div>
        {activeConvId && (
          <Badge variant={wsConnected ? "default" : "outline"} className="self-start">
            {wsConnected ? (
              <Wifi className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <WifiOff className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
            )}
            {wsConnected ? "Live WebSocket Connected" : "Connecting WebSocket..."}
          </Badge>
        )}
      </div>

      <SectionSubnav items={COMMUNICATION_SUBNAV} ariaLabel="Communication sections" />

      {chatError && <Alert variant="destructive">{chatError}</Alert>}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Conversation Sidebar */}
        <Card className="lg:col-span-1">
          <CardContent className="p-3 space-y-2">
            <p className="px-2 py-1 text-xs font-bold uppercase tracking-wider text-slate-500">
              Conversations ({conversationsQuery.data?.length ?? 0})
            </p>
            {!conversationsQuery.data || conversationsQuery.data.length === 0 ? (
              <div className="px-2 py-8 text-center space-y-3">
                <p className="text-sm text-slate-500">
                  Your conversations will appear here when you connect with other students.
                </p>
                <Button size="sm" variant="outline" asChild>
                  <Link to="/discover">Find a Student</Link>
                </Button>
              </div>
            ) : (
              <div className="space-y-1">
                {conversationsQuery.data.map((conv) => (
                  <button
                    key={conv.id}
                    type="button"
                    onClick={() => {
                      setSelectedConvId(conv.id);
                      setSearchParams({ conversation: conv.id });
                    }}
                    className={`w-full rounded-xl p-3 text-left transition-colors cursor-pointer ${
                      conv.id === activeConvId
                        ? "bg-navy-900 text-white"
                        : "hover:bg-slate-100 text-navy-900"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm truncate">
                        {conv.peer?.full_name ?? "Student"}
                      </span>
                      {conv.unread_count > 0 && (
                        <Badge className="bg-emerald-500 text-navy-950">{conv.unread_count}</Badge>
                      )}
                    </div>
                    <div className="mt-1 flex items-center justify-between text-xs opacity-75">
                      <span className="truncate">
                        {conv.last_message_preview || (conv.kind === "session" ? "Session chat" : "Direct chat")}
                      </span>
                      <span className="uppercase text-[10px] ml-2">{conv.kind}</span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Active Chat Stream */}
        <Card className="lg:col-span-2 flex flex-col min-h-[460px]">
          {!activeConversation ? (
            <CardContent className="flex flex-1 flex-col items-center justify-center p-10 text-center text-slate-500">
              <MessageSquare className="h-10 w-10 mb-3 text-slate-300" aria-hidden="true" />
              <p className="text-sm">Select a conversation to view real-time messages.</p>
            </CardContent>
          ) : (
            <>
              <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
                <div>
                  <p className="font-display font-bold text-navy-900">
                    {activeConversation.peer?.full_name}
                  </p>
                  <p className="text-xs text-slate-500">
                    @{activeConversation.peer?.username} ·{" "}
                    {activeConversation.kind === "session" ? "Session thread" : "1-on-1 chat"}
                  </p>
                </div>
                {activeConversation.peer && (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => blockMutation.mutate(activeConversation.peer!.id)}
                  >
                    <Ban className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                    Block
                  </Button>
                )}
              </div>

              <div className="flex-1 overflow-y-auto p-5 space-y-3 max-h-[420px]">
                {liveMessages.length === 0 ? (
                  <p className="text-center text-sm text-slate-400 py-10">
                    No messages yet. Say hello!
                  </p>
                ) : (
                  liveMessages.map((msg) => {
                    const isMine = msg.sender_id === user?.id;
                    return (
                      <div
                        key={msg.id}
                        className={`flex flex-col ${isMine ? "items-end" : "items-start"}`}
                      >
                        <div
                          className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm ${
                            isMine
                              ? "bg-navy-900 text-white"
                              : "bg-slate-100 text-navy-900"
                          }`}
                        >
                          {msg.body && <p className="whitespace-pre-wrap">{msg.body}</p>}
                          {msg.attachment_url && msg.attachment_name && (
                            <button
                              type="button"
                              onClick={() =>
                                handleDownloadAttachment(
                                  msg.attachment_url!,
                                  msg.attachment_name!
                                )
                              }
                              className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-white/15 px-2.5 py-1 text-xs font-medium underline cursor-pointer"
                            >
                              <Download className="h-3.5 w-3.5" aria-hidden="true" />
                              {msg.attachment_name}
                            </button>
                          )}
                        </div>
                        <div className="mt-1 flex items-center gap-1.5 text-[11px] text-slate-400">
                          <span>{new Date(msg.created_at).toLocaleTimeString()}</span>
                          {!isMine && (
                            <button
                              type="button"
                              onClick={async () => {
                                try {
                                  await apiClient.post(`/messages/${msg.id}/report`, {
                                    reason: "Inappropriate chat message",
                                    details: `Reported from conversation ${activeConversation.id}`,
                                  });
                                  setChatError("Message reported to Growvia moderation team.");
                                } catch (err) {
                                  setChatError(
                                    err instanceof ApiClientError
                                      ? err.message
                                      : "Could not report message."
                                  );
                                }
                              }}
                              className="inline-flex items-center gap-0.5 text-amber-600 hover:underline cursor-pointer"
                              aria-label="Report message"
                            >
                              <Flag className="h-3 w-3" aria-hidden="true" />
                              Report
                            </button>
                          )}
                          {isMine && (
                            <CheckCheck
                              className={`h-3.5 w-3.5 ${
                                msg.is_read ? "text-emerald-600" : "text-slate-300"
                              }`}
                              aria-label={msg.is_read ? "Read" : "Sent"}
                            />
                          )}
                        </div>
                      </div>
                    );
                  })
                )}
              </div>

              <form onSubmit={handleSend} className="border-t border-slate-100 p-4 space-y-2">
                {pendingAttachment && (
                  <div className="flex items-center justify-between rounded-lg bg-emerald-50 px-3 py-1.5 text-xs text-emerald-900">
                    <span>Attached: {pendingAttachment.filename}</span>
                    <button
                      type="button"
                      className="font-semibold underline cursor-pointer"
                      onClick={() => setPendingAttachment(null)}
                    >
                      Remove
                    </button>
                  </div>
                )}
                <div className="flex items-center gap-2">
                  <label className="inline-flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-slate-300 hover:bg-slate-50">
                    <Paperclip className="h-4 w-4 text-slate-600" aria-hidden="true" />
                    <input
                      type="file"
                      accept=".png,.jpg,.jpeg,.webp,.pdf,.txt,.md"
                      onChange={handleFilePick}
                      className="sr-only"
                      aria-label="Attach file"
                    />
                  </label>
                  <Input
                    value={draftBody}
                    onChange={(e) => setDraftBody(e.target.value)}
                    placeholder="Write a message..."
                    aria-label="Message body"
                  />
                  <Button
                    type="submit"
                    variant="navy"
                    disabled={!draftBody.trim() && !pendingAttachment}
                  >
                    <Send className="h-4 w-4" aria-hidden="true" />
                    Send
                  </Button>
                </div>
              </form>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
