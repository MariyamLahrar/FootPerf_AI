import { api } from "./api";
import type { IpgRanking, Performance } from "./playerApi";
import type {
  Absence,
  AdminDashboardData,
  AttendanceInput,
  AvailabilitySummary,
  Match,
  MatchDetail,
  Page,
  PerformanceRow,
  Player,
  PlayerDetail,
  PlayerStatInput,
  StaffMember,
  Team,
  TeamDetail,
  Training,
  TrainingDetail,
  User,
  UserDetail,
} from "../types";

export type Params = Record<string, string | number | boolean | null | undefined>;

/** Supprime les filtres vides pour garder des URL propres. */
export function clean(params: Params = {}): Params {
  return Object.fromEntries(Object.entries(params).filter(([, value]) => value !== "" && value !== null && value !== undefined));
}

async function get<T>(url: string, params?: Params): Promise<T> {
  const { data } = await api.get<T>(url, { params: clean(params) });
  return data;
}

async function post<T>(url: string, body?: unknown): Promise<T> {
  const { data } = await api.post<T>(url, body);
  return data;
}

async function patch<T>(url: string, body: unknown): Promise<T> {
  const { data } = await api.patch<T>(url, body);
  return data;
}

async function put<T>(url: string, body: unknown): Promise<T> {
  const { data } = await api.put<T>(url, body);
  return data;
}

export const adminApi = {
  dashboard: (params?: Params) => get<AdminDashboardData>("/dashboard/admin", params),

  // Comptes
  users: (params?: Params) => get<Page<User>>("/users", params),
  user: (id: string) => get<UserDetail>(`/users/${id}`),
  createUser: (body: unknown) => post<{ user: User; temporary_password: string }>("/users", body),
  updateUser: (id: string, body: unknown) => patch<User>(`/users/${id}`, body),
  resetPassword: (id: string) => post<{ temporary_password: string }>(`/users/${id}/reset-password`),

  // Equipes
  teams: (params?: Params) => get<Team[]>("/teams", params),
  teamFilters: () => get<{ seasons: string[]; categories: string[] }>("/teams/filters"),
  team: (id: string) => get<TeamDetail>(`/teams/${id}`),
  createTeam: (body: unknown) => post<Team>("/teams", body),
  updateTeam: (id: string, body: unknown) => patch<Team>(`/teams/${id}`, body),
  setTeamPlayers: (id: string, ids: string[]) => put<{ players: number }>(`/teams/${id}/players`, { ids }),
  setTeamStaff: (id: string, ids: string[]) => put<{ staff: number }>(`/teams/${id}/staff`, { ids }),

  // Staff
  staff: (params?: Params) => get<StaffMember[]>("/staff", params),
  staffCapabilities: () => get<Record<string, string[]>>("/staff/capabilities"),
  createStaff: (body: unknown) => post<StaffMember>("/staff", body),
  updateStaff: (id: string, body: unknown) => patch<StaffMember>(`/staff/${id}`, body),

  // Joueurs
  players: (params?: Params) => get<Page<Player>>("/players", params),
  player: (id: string) => get<PlayerDetail>(`/players/${id}`),
  createPlayer: (body: unknown) => post<Player>("/players", body),
  updatePlayer: (id: string, body: unknown) => patch<Player>(`/players/${id}`, body),
  importPlayers: (content: string) =>
    post<{ created: number; errors: { line: number; message: string }[] }>("/players/import", { content }),

  // Matchs
  matches: (params?: Params) => get<Page<Match>>("/matches", params),
  match: (id: string) => get<MatchDetail>(`/matches/${id}`),
  createMatch: (body: unknown) => post<Match>("/matches", body),
  updateMatch: (id: string, body: unknown) => patch<Match>(`/matches/${id}`, body),
  archiveMatch: (id: string) => post<Match>(`/matches/${id}/archive`),
  saveMatchStats: (id: string, rows: PlayerStatInput[]) => put<MatchDetail>(`/matches/${id}/stats`, { rows }),

  // Entrainements
  trainings: (params?: Params) => get<Page<Training>>("/trainings", params),
  training: (id: string) => get<TrainingDetail>(`/trainings/${id}`),
  createTraining: (body: unknown) => post<Training>("/trainings", body),
  updateTraining: (id: string, body: unknown) => patch<Training>(`/trainings/${id}`, body),
  archiveTraining: (id: string) => post<Training>(`/trainings/${id}/archive`),
  saveAttendance: (id: string, rows: AttendanceInput[]) => put<TrainingDetail>(`/trainings/${id}/attendance`, { rows }),

  // Analyse
  performance: (params?: Params) => get<{ players: PerformanceRow[]; count: number }>("/performance/players", params),
  ipgRanking: (params?: Params) => get<IpgRanking>("/performance/ipg", params),
  playerPerformance: (id: string, periodDays = 45) => get<Performance>(`/performance/players/${id}`, { period_days: periodDays }),
  availability: (params?: Params) => get<AvailabilitySummary>("/availability/summary", params),
  absences: (params?: Params) => get<Absence[]>("/availability/absences", params),
  createAbsence: (body: unknown) => post<Absence>("/availability/absences", body),
  updateAbsence: (id: string, body: unknown) => patch<Absence>(`/availability/absences/${id}`, body),

  // Profil connecte
  updateMe: (body: unknown) => patch<User>("/auth/me", body),
  changePassword: (body: unknown) => post<{ access_token: string }>("/auth/change-password", body),
  logoutAll: () => post<void>("/auth/logout-all"),
};
