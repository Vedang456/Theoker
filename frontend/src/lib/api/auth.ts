import { request } from "./client";

// ─────────────────────────────────────
// Auth
// ─────────────────────────────────────
export const auth = {
  config: () => request<{ auth_enabled: boolean }>("/auth/config"),

  register: (data: { name: string; email: string; password: string }) =>
    request("/auth/register", { method: "POST", body: data }),

  login: (data: { email: string; password: string }) =>
    request<{ access_token: string; token_type: string }>("/auth/login", {
      method: "POST",
      body: data,
    }),

  me: () => request<{ id: string; name: string; email: string; created_at: string }>("/auth/me"),
};
