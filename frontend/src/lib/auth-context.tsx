"use client";

import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { auth } from "@/lib/api";

interface User {
  id: string;
  name: string;
  email: string;
  created_at: string;
}

interface AuthContextType {
  user: User | null;
  loading: boolean;
  authEnabled: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [authEnabled, setAuthEnabled] = useState(true);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    auth
      .config()
      .then(({ auth_enabled }) => {
        setAuthEnabled(auth_enabled);
        // With auth off the backend answers /auth/me without a token.
        const hasSession = !auth_enabled || localStorage.getItem("theoker_token");
        return hasSession ? auth.me() : null;
      })
      .then(setUser)
      .catch((e: Error & { status?: number }) => {
        // Only a refused session means "sign in again". A server that is down or failing
        // must not redirect: with login off that bounces between pages forever.
        if (e.status === 401 || e.status === 403) localStorage.removeItem("theoker_token");
        else setProblem(e.message);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await auth.login({ email, password });
    localStorage.setItem("theoker_token", res.access_token);
    const u = await auth.me();
    setUser(u);
  };

  const register = async (name: string, email: string, password: string) => {
    await auth.register({ name, email, password });
    await login(email, password);
  };

  const logout = () => {
    localStorage.removeItem("theoker_token");
    setUser(null);
  };

  if (problem) {
    return (
      <div role="alert" style={{ maxWidth: 520, margin: "20vh auto", padding: 24, textAlign: "center" }}>
        <h2>Theoker&apos;s backend is not responding</h2>
        <p style={{ color: "var(--text-secondary)", margin: "12px 0" }}>{problem}</p>
        <p style={{ color: "var(--text-secondary)", margin: "12px 0" }}>
          Check that the database is running (<code>docker start theoker-postgres</code>) and the backend
          is started on port 8000.
        </p>
        <button className="btn btn-primary" onClick={() => window.location.reload()}>Try again</button>
      </div>
    );
  }

  return (
    <AuthContext.Provider value={{ user, loading, authEnabled, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
