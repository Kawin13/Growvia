import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { Session } from "@supabase/supabase-js";

import { apiClient, setAccessToken } from "@/lib/api-client";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";
import type { AuthTokenResponse, UserPublic } from "@/types/api";

interface AuthContextValue {
  user: UserPublic | null;
  isAuthenticated: boolean;
  isBootstrapping: boolean;
  setSession: (auth: AuthTokenResponse) => void;
  setUser: (user: UserPublic | null) => void;
  refreshSession: () => Promise<UserPublic | null>;
  clearSession: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);
const CACHED_USER_KEY = "growvia_cached_user_v1";

function readCachedUser(userId: string): UserPublic | null {
  try {
    const raw = window.sessionStorage.getItem(CACHED_USER_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as UserPublic;
    return parsed?.id === userId ? parsed : null;
  } catch {
    return null;
  }
}

function writeCachedUser(user: UserPublic | null): void {
  try {
    if (!user) {
      window.sessionStorage.removeItem(CACHED_USER_KEY);
    } else {
      window.sessionStorage.setItem(CACHED_USER_KEY, JSON.stringify(user));
    }
  } catch {
    // Ignore storage quota errors
  }
}

let inFlightProfileFetch: { token: string; promise: Promise<UserPublic | null> } | null = null;

async function fetchProfileForSupabaseSession(session: Session): Promise<UserPublic | null> {
  if (inFlightProfileFetch && inFlightProfileFetch.token === session.access_token) {
    return inFlightProfileFetch.promise;
  }

  const promise = (async (): Promise<UserPublic | null> => {
    setAccessToken(session.access_token);
    try {
      const res = await apiClient.get<UserPublic>("/auth/me");
      writeCachedUser(res.data);
      return res.data;
    } catch {
      const supabase = getSupabaseClient();
      if (!supabase) return null;
      const { data, error } = await supabase
        .from("profiles")
        .select("*")
        .eq("id", session.user.id)
        .maybeSingle();

      if (error || !data) {
        const meta = session.user.user_metadata || {};
        const providers = Array.isArray(session.user.app_metadata?.providers)
          ? (session.user.app_metadata.providers as string[])
          : [];
        return {
          id: session.user.id,
          email: session.user.email || "",
          username:
            (typeof meta.username === "string" && meta.username) ||
            (session.user.email || "student").split("@")[0],
          full_name:
            (typeof meta.full_name === "string" && meta.full_name) ||
            (typeof meta.name === "string" && meta.name) ||
            "Student",
          avatar_url: typeof meta.avatar_url === "string" ? meta.avatar_url : null,
          role: "student",
          college_id: null,
          college_name: typeof meta.college_name === "string" ? meta.college_name : null,
          degree: null,
          branch: null,
          current_academic_year: null,
          graduation_year: null,
          city: null,
          state: null,
          preferred_language: "English",
          bio: null,
          learning_goals: null,
          preferred_learning_format: "one_on_one",
          weekly_availability_hours: 4,
          availability_notes: null,
          profile_visibility: "public",
          is_active: true,
          email_verified: Boolean(session.user.email_confirmed_at),
          college_verified: false,
          onboarding_completed: false,
          has_password: providers.includes("email"),
          google_linked: providers.includes("google"),
          skills_offered: [],
          skills_wanted: [],
          created_at: session.user.created_at,
        };
      }

      const providers = Array.isArray(session.user.app_metadata?.providers)
        ? (session.user.app_metadata.providers as string[])
        : [];
      const fallbackUser: UserPublic = {
        ...(data as Omit<
          UserPublic,
          "is_active" | "has_password" | "google_linked" | "skills_offered" | "skills_wanted"
        >),
        is_active: true,
        has_password: providers.includes("email"),
        google_linked: providers.includes("google"),
        skills_offered: [],
        skills_wanted: [],
      };
      writeCachedUser(fallbackUser);
      return fallbackUser;
    } finally {
      if (inFlightProfileFetch?.token === session.access_token) {
        inFlightProfileFetch = null;
      }
    }
  })();

  inFlightProfileFetch = { token: session.access_token, promise };
  return promise;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserPublic | null>(null);
  const [isBootstrapping, setIsBootstrapping] = useState(true);

  const setSession = useCallback((auth: AuthTokenResponse) => {
    setAccessToken(auth.access_token);
    writeCachedUser(auth.user);
    setUser(auth.user);
  }, []);

  const refreshSession = useCallback(async (): Promise<UserPublic | null> => {
    const supabase = getSupabaseClient();
    if (isSupabaseConfigured && supabase) {
      const { data } = await supabase.auth.getSession();
      if (!data.session) {
        setAccessToken(null);
        writeCachedUser(null);
        setUser(null);
        return null;
      }
      const cached = readCachedUser(data.session.user.id);
      if (cached) {
        setAccessToken(data.session.access_token);
        setUser(cached);
        setIsBootstrapping(false);
      }
      const profile = await fetchProfileForSupabaseSession(data.session);
      setUser(profile);
      return profile;
    }

    try {
      const res = await apiClient.post<AuthTokenResponse>("/auth/refresh");
      setAccessToken(res.data.access_token);
      setUser(res.data.user);
      return res.data.user;
    } catch {
      setAccessToken(null);
      setUser(null);
      return null;
    }
  }, []);

  useEffect(() => {
    let active = true;
    const supabase = getSupabaseClient();

    if (isSupabaseConfigured && supabase) {
      void refreshSession().finally(() => {
        if (active) setIsBootstrapping(false);
      });

      const {
        data: { subscription },
      } = supabase.auth.onAuthStateChange((event, session) => {
        if (!active) return;
        if (event === "INITIAL_SESSION") return;
        if (!session) {
          setAccessToken(null);
          writeCachedUser(null);
          setUser(null);
          return;
        }
        void fetchProfileForSupabaseSession(session).then((profile) => {
          if (active) setUser(profile);
        });
      });

      return () => {
        active = false;
        subscription.unsubscribe();
      };
    }

    void refreshSession().finally(() => {
      if (active) setIsBootstrapping(false);
    });
    return () => {
      active = false;
    };
  }, [refreshSession]);

  const clearSession = useCallback(async () => {
    const supabase = getSupabaseClient();
    if (isSupabaseConfigured && supabase) {
      try {
        await supabase.auth.signOut();
      } finally {
        setAccessToken(null);
        writeCachedUser(null);
        setUser(null);
      }
      return;
    }

    try {
      await apiClient.post("/auth/logout");
    } catch {
      // Clear local session state even if network logout fails.
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isBootstrapping,
      setSession,
      setUser,
      refreshSession,
      clearSession,
    }),
    [user, isBootstrapping, setSession, refreshSession, clearSession]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
