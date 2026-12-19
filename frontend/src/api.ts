import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

export type Role = "user" | "admin";
export type User = { id: string; username: string; email: string | null; role: Role; created_at: string };
export type Page<T> = { data: T[]; meta: { page: number; limit: number; total: number; pages: number } };
export type Source = "mealdb" | "countries";
export type Quality = {
  degraded: boolean;
  sources: Partial<Record<Source, { last_success: string | null; age_hours: number | null; last_error: string | null }>>;
  missing: string[];
};
export type Envelope<T> = { data: T; meta: Record<string, unknown>; quality: Quality };
export type Health = {
  status: "ok" | "degraded" | "down";
  sources: Partial<Record<Source, {
    status: "ok" | "stale" | "failing" | "no_data";
    running: boolean;
    last_success: string | null;
    age_hours: number | null;
    last_error: string | null;
    last_error_at: string | null;
    next_run: string | null;
  }>>;
};
export const SOURCE_NAMES: Record<Source, string> = { mealdb: "TheMealDB", countries: "REST Countries" };
export type Session = { access_token: string; refresh_token: string };
type ApiError = {
  error?: { code: string; message: string; details: { field: string; issue: string }[] | null };
};

const STORAGE_KEY = "mappetit_session";
const listeners = new Set<() => void>();

// Session storage: the tokens live in localStorage so that reloading the page keeps the login.
// getSessionText returns the raw text because React needs a stable value to compare.
export const getSessionText = () => localStorage.getItem(STORAGE_KEY);

export function getSession(): Session | null {
  const text = getSessionText();
  return text ? JSON.parse(text) : null;
}

export function setSession(session: Session | null) {
  if (session) {
    const { access_token, refresh_token } = session;
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ access_token, refresh_token }));
  } else {
    localStorage.removeItem(STORAGE_KEY);
  }
  listeners.forEach((listener) => listener());
}

// Tells React when the session changes, in this tab or in another one ("storage" event).
export function subscribeSession(listener: () => void) {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

// The user id is the "sub" field of the access token.
export function getUserId(session: Session): string {
  const payload = session.access_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  return JSON.parse(atob(payload)).sub;
}

// publicApi is for the calls without an access token (login, register, refresh, logout).
export const publicApi = axios.create({ baseURL: "/api", timeout: 15000 });
export const api = axios.create({ baseURL: "/api", timeout: 15000 });

api.interceptors.request.use((config) => {
  const session = getSession();
  if (session) config.headers.Authorization = `Bearer ${session.access_token}`;
  return config;
});

let refreshing: Promise<void> | null = null;

// Gets a new access token. If several requests expire at once, they all share the same refresh.
// Only a 401 ends the session: a network error must not log the user out.
function refreshSession(): Promise<void> {
  refreshing ??= (async () => {
    const session = getSession();
    if (!session) throw new Error("No session");
    try {
      const { data } = await publicApi.post("/auth/refresh", { refresh_token: session.refresh_token });
      // If the user logged out meanwhile, the session must not come back.
      if (getSession()) setSession({ ...session, access_token: data.access_token });
    } catch (error) {
      if (axios.isAxiosError(error) && error.response?.status === 401) setSession(null);
      throw error;
    }
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

// Expired token: refresh it and repeat the request once. Any other 401 ends the session.
api.interceptors.response.use(undefined, async (error: AxiosError<ApiError>) => {
  const config = error.config as (InternalAxiosRequestConfig & { retried?: boolean }) | undefined;
  if (!config || error.response?.status !== 401) throw error;
  if (error.response.data.error?.code === "TOKEN_EXPIRED" && !config.retried) {
    config.retried = true;
    await refreshSession();
    return api(config);
  }
  setSession(null);
  throw error;
});

// Turns any error into a text for the user, using the API's single error format.
export function errorText(error: unknown): string {
  if (axios.isAxiosError<ApiError>(error)) {
    const body = error.response?.data?.error;
    if (!body) return "The server is not available. Try again later.";
    const details = body.details?.map((d) => `${d.field}: ${d.issue}`).join("; ");
    return details ? `${body.message} (${details})` : body.message;
  }
  return "Something went wrong.";
}
