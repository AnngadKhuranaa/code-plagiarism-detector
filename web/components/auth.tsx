"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { User } from "@/lib/types";

type AuthState = { status: "loading" } | { status: "anonymous" } | { status: "user"; user: User };

interface AuthContext {
  state: AuthState;
  signIn: (user: User) => void;
  signOut: () => Promise<void>;
}

const Ctx = createContext<AuthContext | null>(null);

/**
 * Session lives in an HttpOnly cookie the browser attaches by itself; JS never sees
 * the token. This provider only asks "who am I?" once and remembers the answer.
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    api.auth.me().then(
      (user) => !cancelled && setState({ status: "user", user }),
      (error: unknown) => {
        // 401 = signed out. Any other failure (API down) also lands on the login page,
        // which then shows the real error when the person tries to sign in.
        if (!cancelled && !(error instanceof ApiError && error.status === 401)) console.error(error);
        if (!cancelled) setState({ status: "anonymous" });
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  const signIn = useCallback((user: User) => setState({ status: "user", user }), []);
  const signOut = useCallback(async () => {
    await api.auth.logout();
    setState({ status: "anonymous" });
  }, []);

  const value = useMemo(() => ({ state, signIn, signOut }), [state, signIn, signOut]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthContext {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/** Redirects: signed-out visitors to /login, signed-in ones away from it. */
export function useAuthRedirect(require: "user" | "anonymous") {
  const { state } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (require === "user" && state.status === "anonymous") router.replace("/login");
    if (require === "anonymous" && state.status === "user") router.replace("/");
  }, [require, state.status, router]);
  return state;
}
