import axios, { type AxiosRequestConfig, type InternalAxiosRequestConfig } from "axios";
import type { ApiErrorResponse, DashboardSummary, TokenResponse, User } from "../types";

export const TOKEN_KEY = "footperf_access_token";
const baseURL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api";

export const api = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
  timeout: 15_000,
  withCredentials: true, // cookie httpOnly du refresh token
});

// ------------------------------------------------------------------ jeton d'acces
export function getAccessToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setAccessToken(token: string | null): void {
  if (token) sessionStorage.setItem(TOKEN_KEY, token);
  else sessionStorage.removeItem(TOKEN_KEY);
  window.dispatchEvent(new CustomEvent<string | null>("footperf:token", { detail: token }));
}

let refreshPromise: Promise<string> | null = null;

/** Renouvelle le jeton d'acces via le cookie de session (une seule requete a la fois). */
export function refreshAccessToken(): Promise<string> {
  if (!refreshPromise) {
    refreshPromise = axios
      .post<TokenResponse>(`${baseURL}/auth/refresh`, null, { withCredentials: true, timeout: 10_000 })
      .then(({ data }) => {
        setAccessToken(data.access_token);
        return data.access_token;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

const AUTH_ENDPOINTS = ["/auth/login", "/auth/refresh", "/auth/logout"];

api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    if (!axios.isAxiosError(error) || error.response?.status !== 401) return Promise.reject(error);
    const config = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    if (!config || config._retry || AUTH_ENDPOINTS.some((path) => config.url?.startsWith(path))) {
      return Promise.reject(error);
    }
    config._retry = true;
    try {
      const token = await refreshAccessToken();
      config.headers.Authorization = `Bearer ${token}`;
      return api(config);
    } catch {
      setAccessToken(null);
      window.dispatchEvent(new Event("footperf:unauthorized"));
      return Promise.reject(error);
    }
  },
);

// ------------------------------------------------------------------ erreurs
export function apiErrorMessage(error: unknown, fallback = "Une erreur est survenue. Réessayez."): string {
  if (axios.isAxiosError<ApiErrorResponse>(error)) {
    const body = error.response?.data?.error;
    if (body?.details?.length) {
      const detail = body.details[0];
      const message = detail.message.replace(/^Value error, /, "");
      return detail.field ? `${message}` : message;
    }
    if (body?.message) return body.message;
    if (!error.response) return "L’API FootPerf AI est injoignable. Vérifiez que le backend est démarré.";
  }
  return fallback;
}

export function apiFieldErrors(error: unknown): Record<string, string> {
  if (!axios.isAxiosError<ApiErrorResponse>(error)) return {};
  const details = error.response?.data?.error?.details ?? [];
  return Object.fromEntries(
    details
      .filter((detail) => detail.field)
      .map((detail) => [detail.field.split(".").pop() ?? detail.field, detail.message.replace(/^Value error, /, "")]),
  );
}

// ------------------------------------------------------------------ telechargements
export async function downloadFile(url: string, config?: AxiosRequestConfig): Promise<string> {
  const response = await api.get<Blob>(url, { ...config, responseType: "blob", timeout: 60_000 });
  const disposition = String(response.headers["content-disposition"] ?? "");
  const filename = /filename="?([^"]+)"?/.exec(disposition)?.[1] ?? "export";
  const objectUrl = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1_000);
  return filename;
}

// ------------------------------------------------------------------ authentification
export async function fetchCurrentUser(): Promise<User> {
  const { data } = await api.get<User>("/auth/me");
  return data;
}

export async function signInRequest(email: string, password: string): Promise<TokenResponse> {
  const { data } = await api.post<TokenResponse>("/auth/login", { email, password });
  return data;
}

export async function signOutRequest(): Promise<void> {
  await api.post("/auth/logout").catch(() => undefined);
}

export async function fetchDashboard(role: "staff" | "player"): Promise<DashboardSummary> {
  const { data } = await api.get<DashboardSummary>(`/dashboard/${role}`);
  return data;
}
