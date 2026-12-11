import { createContext, useContext, useEffect, useMemo, useState } from "react";

import { api } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api("/api/me")
      .then((data) => {
        if (!cancelled) {
          setUser(data.user ?? null);
        }
      })
      .catch((error) => {
        if (cancelled) {
          return;
        }
        setUser(null);
        if (error.status !== 401) {
          setLoadError(error.message || "Could not reach the server.");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setReady(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const value = useMemo(() => {
    async function login(email, password) {
      const data = await api("/api/login", {
        method: "POST",
        body: { email, password },
      });
      setUser(data.user);
      return data.user;
    }

    async function register(email, password) {
      const data = await api("/api/register", {
        method: "POST",
        body: { email, password },
      });
      setUser(data.user);
      return data.user;
    }

    async function logout() {
      try {
        await api("/api/logout", { method: "POST" });
      } finally {
        setUser(null);
      }
    }

    return { user, ready, loadError, login, register, logout, setUser };
  }, [user, ready, loadError]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (value === null) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return value;
}
