"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import styles from "./auth.module.css";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { login, authEnabled } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authEnabled) router.replace("/dashboard");
  }, [authEnabled, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(email, password);
      router.push("/dashboard");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  };

  if (!authEnabled) return null;

  return (
    <div className={styles.authPage}>
      <div className={styles.authContainer}>
        <div className={styles.authHeader}>
          <h1 className={styles.logo}>Theoker</h1>
          <p className={styles.tagline}>Context Discovery OS</p>
        </div>

        <form onSubmit={handleSubmit} className={styles.authForm}>
          <h2 className={styles.formTitle}>Sign In</h2>

          {error && (
            <div className={styles.error}>
              {error === "Invalid email or password" ? (
                <>
                  It seems you don&apos;t have an account yet.{" "}
                  <a href="/register" style={{ textDecoration: "underline", fontWeight: "bold" }}>
                    Sign Up
                  </a>
                </>
              ) : (
                error
              )}
            </div>
          )}

          <div className={styles.field}>
            <label htmlFor="email">Email</label>
            <input
              id="email"
              type="email"
              className="input"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className={styles.field}>
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              className="input"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={loading} style={{ width: "100%", padding: "12px" }}>
            {loading ? "Signing in..." : "Sign In"}
          </button>

          <p className={styles.switchLink}>
            Don&apos;t have an account? <a href="/register">Create one</a>
          </p>
        </form>
      </div>
    </div>
  );
}
