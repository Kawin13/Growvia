import axios, { type AxiosError, type InternalAxiosRequestConfig } from "axios";

import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";
import type { ApiErrorEnvelope, AuthTokenResponse } from "@/types/api";

function normalizeApiBaseUrl(raw?: string): string {
  const trimmed = (raw || "/api/v1").trim().replace(/\/+$/, "");
  if (!trimmed) return "/api/v1";
  if (trimmed.endsWith("/api/v1")) return trimmed;
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return `${trimmed}/api/v1`;
  }
  return trimmed;
}

export const API_BASE_URL = normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL);

let accessToken: string | null = null;
let refreshPromise: Promise<string | null> | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

/**
 * Resolve a valid Bearer token, hydrating from Supabase sessionStorage when needed
 * (e.g. after page navigation, HMR reload, or background Supabase token rotation).
 */
export async function ensureAccessToken(): Promise<string | null> {
  if (accessToken) {
    return accessToken;
  }
  const supabase = getSupabaseClient();
  if (isSupabaseConfigured && supabase) {
    try {
      const { data } = await supabase.auth.getSession();
      if (data.session?.access_token) {
        setAccessToken(data.session.access_token);
        return data.session.access_token;
      }
    } catch {
      return null;
    }
  }
  return accessToken;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly fieldErrors?: Array<{ field: string; message: string }>;

  constructor(
    message: string,
    status: number,
    code = "REQUEST_FAILED",
    requestId?: string,
    fieldErrors?: Array<{ field: string; message: string }>
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.fieldErrors = fieldErrors;
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
  const isPublicAuthPost =
    config.url?.includes("/auth/login") ||
    config.url?.includes("/auth/register") ||
    config.url?.includes("/auth/refresh");

  if (!isPublicAuthPost && !config.headers.Authorization) {
    const token = await ensureAccessToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

async function attemptTokenRefresh(): Promise<string | null> {
  if (!refreshPromise) {
    const supabase = getSupabaseClient();
    if (isSupabaseConfigured && supabase) {
      refreshPromise = supabase.auth
        .refreshSession()
        .then(async ({ data, error }) => {
          if (!error && data.session?.access_token) {
            setAccessToken(data.session.access_token);
            return data.session.access_token;
          }
          const current = await supabase.auth.getSession();
          const fallbackToken = current.data.session?.access_token ?? null;
          setAccessToken(fallbackToken);
          return fallbackToken;
        })
        .catch(() => {
          setAccessToken(null);
          return null;
        })
        .finally(() => {
          refreshPromise = null;
        });
    } else {
      refreshPromise = apiClient
        .post<AuthTokenResponse>("/auth/refresh")
        .then((res) => {
          setAccessToken(res.data.access_token);
          return res.data.access_token;
        })
        .catch(() => {
          setAccessToken(null);
          return null;
        })
        .finally(() => {
          refreshPromise = null;
        });
    }
  }
  return refreshPromise;
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<ApiErrorEnvelope>) => {
    const originalConfig = error.config as
      | (InternalAxiosRequestConfig & { _retry?: boolean })
      | undefined;

    const isAuthEndpoint =
      originalConfig?.url?.includes("/auth/login") ||
      originalConfig?.url?.includes("/auth/register") ||
      originalConfig?.url?.includes("/auth/refresh");

    if (error.response?.status === 401 && originalConfig && !originalConfig._retry && !isAuthEndpoint) {
      originalConfig._retry = true;
      const newToken = await attemptTokenRefresh();
      if (newToken) {
        originalConfig.headers.Authorization = `Bearer ${newToken}`;
        return apiClient(originalConfig);
      }
    }

    const envelope = error.response?.data?.error;
    const status = error.response?.status ?? 0;
    const message =
      envelope?.message ||
      (status === 0
        ? "Unable to reach the Growvia server. Please verify the backend is running."
        : "An unexpected error occurred.");

    return Promise.reject(
      new ApiClientError(
        message,
        status,
        envelope?.code ?? "NETWORK_ERROR",
        envelope?.request_id,
        envelope?.details?.fields
      )
    );
  }
);
