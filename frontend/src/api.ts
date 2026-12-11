import { reactive } from "vue";

export interface Category { id: number; name: string }
export interface Item {
  id: number; owner: string; title: string; description: string; photo: string | null;
  category: number; category_name: string; status: string; status_display: string; created_at: string;
}
export interface Offer {
  id: number; from_item: number; from_item_title: string; from_owner: string;
  to_item: number; to_item_title: string; to_owner: string;
  status: string; status_display: string; created_at: string; resolved_at: string | null;
}
export interface Page<T> { count: number; results: T[] }

const saved = (key: string) => localStorage.getItem(key);
export const auth = reactive({ access: saved("access"), refresh: saved("refresh"), username: saved("username") });

export function setSession(access: string | null, refresh: string | null, username: string | null) {
  auth.access = access; auth.refresh = refresh; auth.username = username;
  for (const [key, value] of Object.entries({ access, refresh, username })) {
    if (value) localStorage.setItem(key, value); else localStorage.removeItem(key);
  }
}
export const logout = () => setSession(null, null, null);

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function errorText(data: any): string {
  if (!data) return "Ошибка запроса";
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.join(" ");
  if (data.detail) return String(data.detail);
  return Object.entries(data)
    .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(" ") : value}`)
    .join("; ");
}

interface Options { method?: string; body?: unknown; query?: Record<string, string | number | undefined | null> }

async function send(path: string, opts: Options): Promise<Response> {
  const headers: Record<string, string> = {};
  if (auth.access) headers.Authorization = `Bearer ${auth.access}`;
  let body: BodyInit | undefined;
  if (opts.body instanceof FormData) body = opts.body;
  else if (opts.body !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.body); }
  const pairs = Object.entries(opts.query ?? {}).filter(([, v]) => v !== undefined && v !== null && v !== "");
  const qs = pairs.length ? "?" + new URLSearchParams(pairs.map(([k, v]) => [k, String(v)])).toString() : "";
  return fetch(`/api${path}${qs}`, { method: opts.method ?? "GET", headers, body });
}

export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  let res = await send(path, opts);
  if (res.status === 401 && auth.refresh) {
    // токен доступа живёт недолго: пробуем обновить его и повторить запрос
    const r = await fetch("/api/auth/refresh/", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh: auth.refresh }),
    });
    if (r.ok) setSession((await r.json()).access, auth.refresh, auth.username); else logout();
    res = await send(path, opts);
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, errorText(data));
  return data as T;
}

export async function login(username: string, password: string) {
  const t = await api<{ access: string; refresh: string }>("/auth/login/", { method: "POST", body: { username, password } });
  setSession(t.access, t.refresh, username);
}
export async function register(username: string, email: string, password: string) {
  await api("/auth/register/", { method: "POST", body: { username, email, password } });
  await login(username, password);
}
// фото запрашиваем через адрес самой страницы (прокси Vite), а не напрямую с порта 8000
export const mediaUrl = (url: string) => new URL(url, window.location.origin).pathname;