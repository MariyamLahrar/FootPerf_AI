import axios from "axios";
import type { DashboardSummary, TokenResponse, User } from "../types";

export const TOKEN_KEY = "footperf_access_token";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api",
  headers: { "Content-Type": "application/json" },
  timeout: 10_000,
});

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      sessionStorage.removeItem(TOKEN_KEY);
      window.dispatchEvent(new Event("footperf:unauthorized"));
    }
    return Promise.reject(error);
  },
);

export async function fetchCurrentUser(): Promise<User> {
  const { data } = await api.get<User>("/auth/me");
  return data;
}

export async function signInRequest(email: string, password: string): Promise<TokenResponse> {
  const { data } = await api.post<TokenResponse>("/auth/login", { email, password });
  return data;
}

export async function fetchUsers(role?: User["role"]): Promise<User[]> {
  const { data } = await api.get<User[]>("/users", { params: role ? { role } : undefined });
  return data;
}

export async function fetchDashboard(role: User["role"]): Promise<DashboardSummary> {
  const { data } = await api.get<DashboardSummary>(`/dashboard/${role}`);
  return data;
}
