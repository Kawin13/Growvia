import { useEffect, useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { useAuth } from "@/features/auth/auth-context";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";

const inFlightExchanges = new Map<string, Promise<string | null>>();

async function exchangeCodeOnce(code: string): Promise<string | null> {
  const supabase = getSupabaseClient();
  if (!supabase) return null;

  const { data: current } = await supabase.auth.getSession();
  if (current.session) {
    return null;
  }

  let promise = inFlightExchanges.get(code);
  if (!promise) {
    promise = supabase.auth
      .exchangeCodeForSession(code)
      .then(({ error }) => (error ? error.message : null))
      .finally(() => {
        inFlightExchanges.delete(code);
      });
    inFlightExchanges.set(code, promise);
  }
  return promise;
}

export function GoogleCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { refreshSession } = useAuth();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const errorDesc = searchParams.get("error_description") || searchParams.get("error");
    if (errorDesc) {
      setError(errorDesc);
      return;
    }

    const nextParam = searchParams.get("next");
    const safeNext =
      nextParam && nextParam.startsWith("/") && !nextParam.startsWith("//")
        ? nextParam
        : null;

    const finalize = async () => {
      let exchangeError: string | null = null;
      if (isSupabaseConfigured) {
        const code = searchParams.get("code");
        if (code) {
          exchangeError = await exchangeCodeOnce(code);
        }
      }

      const user = await refreshSession();
      if (!active) return;

      if (user) {
        const destination =
          safeNext || (user.onboarding_completed ? "/dashboard" : "/onboarding");
        navigate(destination, { replace: true });
        return;
      }

      setError(
        exchangeError ||
          "Google authentication could not be finalized. Please sign in again."
      );
    };

    void finalize();
    return () => {
      active = false;
    };
  }, [navigate, refreshSession, searchParams]);

  return (
    <div className="mx-auto flex min-h-[50vh] max-w-md flex-col items-center justify-center gap-4 px-4">
      {error ? (
        <>
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </Alert>
          <Link to="/sign-in" className="text-sm font-semibold text-emerald-700 hover:underline">
            Return to Sign In
          </Link>
        </>
      ) : (
        <div className="flex items-center gap-2.5 text-sm font-medium text-slate-600">
          <Loader2 className="h-4 w-4 animate-spin text-emerald-600" aria-hidden="true" />
          Completing secure Google sign-in...
        </div>
      )}
    </div>
  );
}
