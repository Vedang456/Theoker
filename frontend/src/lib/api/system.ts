import { request } from "./client";

export const system = {
  health: () => request<{ status: string }>("/health"),
};
