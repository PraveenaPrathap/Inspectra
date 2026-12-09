import { apiRequest, loginRequest } from "@/lib/api";
import type { TokenResponse, User } from "@/lib/types";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/router";
import { useToast } from "@/context/ToastContext";

type Registration = {
  name: string;
  email: string;
  password: string;
  password_confirmation: string;
};

type AuthValue = {
  user: User | null;
  accessToken: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (data: Registration) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const acceptSession = useCallback((response: TokenResponse) => {
    setAccessToken(response.access_token);
    setUser(response.user);
  }, []);
  const router = useRouter();
  const toast = useToast();

  useEffect(() => {
    apiRequest<TokenResponse>("/auth/refresh", { method: "POST", body: JSON.stringify({}) })
      .then(acceptSession)
      .catch(() => {
        setAccessToken(null);
        setUser(null);
        try {
          if (!["/", "/auth", "/hr", "/opportunities", "/quick-check"].includes(router.asPath)) {
            router.push("/");
          }
        } catch {}
      })
      .finally(() => setLoading(false));
  }, [acceptSession, router.asPath]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const lost = () => {
      setAccessToken(null);
      setUser(null);
      try {
        toast.show("Session expired — please sign in again");
      } catch {}
      try {
        if (!["/", "/auth", "/hr", "/opportunities", "/quick-check"].includes(router.asPath)) {
          router.push("/");
        }
      } catch {}
    };
    window.addEventListener("inspectra:session-lost", lost);
    return () => window.removeEventListener("inspectra:session-lost", lost);
  }, [router.asPath, router, toast]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const handler = (e: Event) => {
      try {
        const payload = (e as CustomEvent<TokenResponse>).detail as TokenResponse;
        if (payload) acceptSession(payload);
      } catch {
        // ignore malformed events
      }
    };
    window.addEventListener("inspectra:session", handler as EventListener);
    return () => window.removeEventListener("inspectra:session", handler as EventListener);
  }, [acceptSession]);

  const value = useMemo<AuthValue>(() => ({
    user,
    accessToken,
    loading,
    login: async (email, password) => {
      const response = await loginRequest(email, password);
      acceptSession(response);
      return response.user;
    },
    register: async (data) => acceptSession(await apiRequest<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(data),
    })),
    logout: async () => {
      if (accessToken) {
        try {
          await apiRequest<void>("/auth/logout", { method: "POST" }, accessToken);
        } finally {
          setAccessToken(null);
          setUser(null);
        }
      }
    },
  }), [accessToken, acceptSession, loading, user]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
