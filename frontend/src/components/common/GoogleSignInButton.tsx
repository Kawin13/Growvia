import { useState } from "react";

import { Button } from "@/components/ui/button";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";

interface GoogleSignInButtonProps {
  label?: string;
  onClick?: () => void;
  onError?: (message: string) => void;
  disabled?: boolean;
}

export function GoogleSignInButton({
  label = "Continue with Google",
  onClick,
  onError,
  disabled = false,
}: GoogleSignInButtonProps) {
  const [pending, setPending] = useState(false);
  const apiBase = import.meta.env.VITE_API_BASE_URL || "/api/v1";

  const handleDefaultRedirect = async () => {
    const supabase = getSupabaseClient();
    if (isSupabaseConfigured && supabase) {
      setPending(true);
      const { error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: {
          redirectTo: `${window.location.origin}/auth/google/callback`,
          queryParams: {
            access_type: "online",
            prompt: "select_account",
          },
        },
      });
      if (error) {
        setPending(false);
        onError?.(error.message);
      }
      return;
    }
    window.location.assign(`${apiBase}/auth/google/login`);
  };

  return (
    <Button
      type="button"
      variant="outline"
      className="w-full font-semibold"
      disabled={disabled || pending}
      onClick={onClick ?? (() => void handleDefaultRedirect())}
    >
      <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
        <path
          fill="#4285F4"
          d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
        />
        <path
          fill="#34A853"
          d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
        />
        <path
          fill="#FBBC05"
          d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
        />
        <path
          fill="#EA4335"
          d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
        />
      </svg>
      {pending ? "Redirecting to Google..." : label}
    </Button>
  );
}
