import { apiRequest, loginRequest } from "@/lib/api";
import type { TokenResponse, User } from "@/lib/types";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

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
  login: (email: string, password: string) => Promise<void>;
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

  useEffect(() => {
    apiRequest<TokenResponse>("/auth/refresh", { method: "POST", body: JSON.stringify({}) })
      .then(acceptSession)
      .catch(() => {
        setAccessToken(null);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, [acceptSession]);

  const value = useMemo<AuthValue>(() => ({
    user,
    accessToken,
    loading,
    login: async (email, password) => acceptSession(await loginRequest(email, password)),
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
