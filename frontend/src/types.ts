export type UserRole = "admin" | "staff" | "player";

export interface User {
  id: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
}

export interface AdminKpis {
  total_users: number;
  admins: number;
  staff: number;
  players: number;
  active_users: number;
}

export type DashboardSummary =
  | { role: "admin"; kpis: AdminKpis; recent_users: User[]; empty_message: null }
  | {
      role: "staff" | "player";
      kpis: Record<string, never>;
      recent_users: User[];
      empty_message: string;
    };

export interface ApiErrorResponse {
  error?: {
    code?: string;
    message?: string;
  };
}
