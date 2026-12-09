import type { Capsule, CapsulePayload, User } from "../types/capsule";

const ACCESS_KEY = "tc_access";
const REFRESH_KEY = "tc_refresh";

export function getStoredTokens() {
  return {
    access: localStorage.getItem(ACCESS_KEY),
    refresh: localStorage.getItem(REFRESH_KEY),
  };
}

export function setStoredTokens(access: string, refresh?: string) {
  localStorage.setItem(ACCESS_KEY, access);
  if (refresh) {
    localStorage.setItem(REFRESH_KEY, refresh);
  }
}

export function clearStoredTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

function extractErrorMessage(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const record = data as Record<string, unknown>;
  if (typeof record.detail === "string") return record.detail;
  const messages: string[] = [];
  for (const val of Object.values(record)) {
    if (Array.isArray(val)) {
      messages.push(...val.map(String));
    } else if (typeof val === "string") {
      messages.push(val);
    }
  }
  return messages.length > 0 ? messages.join(" ") : fallback;
}

async function refreshAccessToken(): Promise<string | null> {
  const { refresh } = getStoredTokens();
  if (!refresh) return null;
  const res = await fetch("/api/auth/refresh/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh }),
  });
  if (!res.ok) {
    clearStoredTokens();
    return null;
  }
  const data = (await res.json()) as { access: string; refresh?: string };
  setStoredTokens(data.access, data.refresh);
  return data.access;
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const { access } = getStoredTokens();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (access) {
    headers.set("Authorization", `Bearer ${access}`);
  }

  const res = await fetch(`/api${path}`, { ...init, headers });

  if (res.status === 401 && retry) {
    const newAccess = await refreshAccessToken();
    if (newAccess) {
      return request<T>(path, init, false);
    }
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(extractErrorMessage(data, `Ошибка запроса (${res.status})`));
  }
  return data as T;
}

export const api = {
  register: (username: string, email: string, password: string) =>
    request<{ user: User; access: string; refresh: string }>("/auth/register/", {
      method: "POST",
      body: JSON.stringify({ username, email, password }),
    }),

  login: (username: string, password: string) =>
    request<{ access: string; refresh: string }>("/auth/login/", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),

  me: () => request<User>("/auth/me/"),

  listCapsules: (status?: "locked" | "opened") => {
    const query = status ? `?status=${status}` : "";
    return request<Capsule[]>(`/capsules/${query}`);
  },

  getCapsule: (id: string) => request<Capsule>(`/capsules/${id}/`),

  createCapsule: (payload: CapsulePayload) =>
    request<Capsule>("/capsules/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateCapsule: (id: string, payload: Partial<CapsulePayload>) =>
    request<Capsule>(`/capsules/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteCapsule: (id: string) =>
    request<void>(`/capsules/${id}/`, {
      method: "DELETE",
    }),
};
