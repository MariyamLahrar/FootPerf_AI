import { useQuery } from "@tanstack/react-query";
import { api } from "./api";
import { clean, type Params } from "./adminApi";
import type {
  AcwrZone,
  Dimension,
  IpgRanking,
  NotificationList,
  Performance,
  Recovery,
  StatLine,
  StatTotals,
  TrainingItem,
  LoadSummary,
  WeekLoad,
  WellnessEntry,
  WellnessOverview,
  Zone,
} from "./playerApi";
import type {
  AbsenceType,
  AttendanceStatus,
  Intensity,
  Match,
  MatchResult,
  Position,
  StaffProfile,
  StrongFoot,
  SportStatus,
  Training,
  TrainingStatus,
  TrainingType,
} from "../types";

// ------------------------------------------------------------------ contexte et permissions
export type Capability =
  | "view_team"
  | "view_performance"
  | "manage_matches"
  | "manage_lineup"
  | "edit_match_stats"
  | "manage_training"
  | "record_attendance"
  | "edit_physical_data"
  | "view_load"
  | "view_wellness"
  | "view_wellness_comments"
  | "view_availability"
  | "manage_availability"
  | "view_medical"
  | "edit_medical"
  | "view_reports";

export type StaffModule =
  | "overview"
  | "teams"
  | "players"
  | "matches"
  | "trainings"
  | "calendar"
  | "statistics"
  | "performance"
  | "comparison"
  | "load"
  | "fatigue"
  | "wellness"
  | "recovery"
  | "injuries"
  | "availability"
  | "medical"
  | "alerts"
  | "notifications"
  | "reports"
  | "assistant"
  | "profile"
  | "settings";

export interface StaffTeamRef {
  id: string;
  name: string;
  category: string | null;
  season: string | null;
  logo: string | null;
}

export interface StaffContextData {
  user: { id: string; email: string; first_name: string | null; last_name: string | null };
  member: {
    id: string;
    first_name: string;
    last_name: string;
    email: string | null;
    phone: string | null;
    profile: StaffProfile;
    profile_label: string;
    responsibilities: string | null;
  };
  teams: StaffTeamRef[];
  seasons: string[];
  capabilities: Capability[];
  modules: StaffModule[];
}

// ------------------------------------------------------------------ joueurs
export type StaffAvailabilityStatus = "available" | "limited" | "unavailable";

export interface StaffAvailability {
  status: StaffAvailabilityStatus;
  reason: string | null;
  label: string;
  since: string | null;
  until: string | null;
}

export interface StaffPlayer {
  id: string;
  first_name: string;
  last_name: string;
  photo: string | null;
  jersey_number: number | null;
  primary_position: Position;
  secondary_position: Position | null;
  position_group: string;
  team_id: string | null;
  team_name: string | null;
  age: number | null;
  nationality: string | null;
  strong_foot: StrongFoot | null;
  height_cm: number | null;
  weight_kg: number | null;
  sport_status: SportStatus;
  availability: StaffAvailability;
  stats: { matches: number; starts: number; minutes: number; goals: number; assists: number; pass_accuracy: number | null } | null;
  wellness: { date: string; score: number; zone: Zone; fatigue: number } | null;
}

export interface AvailabilityCounts {
  available: number;
  limited: number;
  unavailable: number;
}

export interface PlayerList {
  items: StaffPlayer[];
  total: number;
  page: number;
  page_size: number;
  summary: AvailabilityCounts;
}

export interface StaffAbsence {
  id: string;
  player_id: string;
  player_name?: string;
  type: AbsenceType;
  label: string;
  start_date: string;
  end_date: string | null;
  note: string | null;
  editable: boolean;
  is_active: boolean;
}

export interface StaffEvent {
  kind: "match" | "training";
  id: string;
  team_id: string;
  team_name: string | null;
  title: string;
  starts_at: string;
  status: string;
  competition?: string | null;
  venue?: string | null;
  result?: MatchResult | null;
  score?: string | null;
  type?: TrainingType;
  intensity?: Intensity;
  duration_min?: number;
  location?: string | null;
}

export interface Injury {
  id: string;
  player_id: string;
  player_name: string;
  team_name: string | null;
  injury_date: string;
  injury_type: string;
  body_area: string;
  side: "left" | "right" | "both" | "none" | null;
  mechanism: string | null;
  context: "training" | "match" | "other";
  severity: "minor" | "moderate" | "severe";
  status: InjuryStatus;
  status_label: string;
  expected_return_date: string | null;
  actual_return_date: string | null;
  confidential_notes: string | null;
  days_out: number;
  overdue: boolean;
  /** Jours de retard sur la date previsionnelle (dossier ouvert), recalcules par le serveur a chaque lecture. */
  overdue_days?: number;
  /** Jours restants avant la date previsionnelle (echeance future), sinon null. */
  days_until_return?: number | null;
  updated_at: string;
}

export type InjuryStatus = "injured" | "rehab" | "return_to_training" | "fit";
export type ReturnDecision = "not_cleared" | "cleared_training" | "cleared_match";

export interface InjuryUpdate {
  id: string;
  update_date: string;
  stage: InjuryStatus;
  stage_label: string;
  note: string | null;
  return_decision: ReturnDecision | null;
  return_decision_label: string | null;
  decided_by: string | null;
  created_at: string;
}

export interface InjuryDetail extends Injury {
  updates: InjuryUpdate[];
}

export interface StaffPlayerDetail {
  player: StaffPlayer;
  profile: { birth_date: string | null; joined_at: string | null; team_season: string | null; team_category: string | null };
  availability: StaffAvailability;
  absences: StaffAbsence[];
  sections: string[];
  statistics?: { totals: StatTotals; matches: StatLine[]; position_group: string; focus: string[] };
  performance?: Performance;
  trainings?: { items: TrainingItem[]; summary: LoadSummary & Record<string, number | string | null>; weekly_load: WeekLoad[]; rules: string[] };
  wellness?: WellnessOverview & { entries: WellnessEntry[] };
  recovery?: Recovery;
  medical?: Injury[];
}

// ------------------------------------------------------------------ equipes
export interface StaffTeam extends StaffTeamRef {
  competition: string | null;
  description: string | null;
  players_count: number;
  staff: { id: string; name: string; profile: StaffProfile; profile_label: string }[];
  availability: AvailabilityCounts;
  record: { played: number; wins: number; draws: number; losses: number };
  next_matches: StaffEvent[];
  next_trainings: StaffEvent[];
}

export interface StaffTeamDetail extends StaffTeam {
  roster: StaffPlayer[];
  positions: Record<string, number>;
  matches: StaffMatch[];
  trainings: StaffTraining[];
  calendar: StaffEvent[];
  performance: {
    goals_for: number;
    goals_against: number;
    pass_accuracy: number | null;
    duel_success: number | null;
    shot_accuracy: number | null;
    series: { match_id: string; date: string; opponent: string; goals_for: number; goals_against: number; result: MatchResult }[];
    top_contributors: { player_id: string; name: string; goals: number; assists: number; minutes: number }[];
  } | null;
}

// ------------------------------------------------------------------ matchs
export type StaffMatch = Match & { formation: string | null };

export interface MatchList {
  items: StaffMatch[];
  total: number;
  page: number;
  page_size: number;
  can_create: boolean;
  competitions: string[];
}

export interface StaffMatchStat {
  player_id: string;
  player_name: string;
  jersey_number: number | null;
  primary_position: Position;
  is_starter: boolean;
  position: Position | null;
  lineup_slot: number | null;
  minutes: number;
  goals: number;
  assists: number;
  shots: number;
  shots_on_target: number;
  passes_attempted: number;
  passes_completed: number;
  dribbles_attempted: number;
  dribbles_completed: number;
  duels: number;
  duels_won: number;
  tackles: number;
  interceptions: number;
  fouls: number;
  yellow_cards: number;
  red_cards: number;
  xg: number | null;
  xa: number | null;
  derived: Record<string, number | null>;
}

export interface StaffMatchDetail extends StaffMatch {
  stats: StaffMatchStat[];
  totals: Record<string, number | null>;
  roster: StaffPlayer[];
  permissions: { edit_match: boolean; edit_lineup: boolean; edit_stats: boolean };
}

export interface LineupRow {
  player_id: string;
  is_starter: boolean;
  position: Position | null;
  lineup_slot: number | null;
}

export type MatchPayload = {
  team_id?: string;
  opponent?: string;
  kickoff_at?: string;
  venue?: string | null;
  competition?: string | null;
  season?: string;
  is_home?: boolean;
  goals_for?: number | null;
  goals_against?: number | null;
  status?: string;
  notes?: string | null;
  formation?: string | null;
};

// ------------------------------------------------------------------ entrainements
export interface Exercise {
  name: string;
  duration_min: number | null;
  intensity: Intensity | null;
  notes: string | null;
}

export type StaffTraining = Training & { exercises: Exercise[] | null };

export interface TrainingList {
  items: StaffTraining[];
  total: number;
  page: number;
  page_size: number;
  can_create: boolean;
  can_import: boolean;
}

export interface StaffAttendance {
  status: AttendanceStatus;
  minutes: number | null;
  distance_km: number | null;
  max_speed_kmh: number | null;
  sprints: number | null;
  accelerations: number | null;
  avg_heart_rate: number | null;
  max_heart_rate: number | null;
  rpe: number | null;
  srpe: number | null;
}

export interface StaffTrainingPlayer extends StaffPlayer {
  attendance: StaffAttendance | null;
  self_rpe: number | null;
}

export interface StaffTrainingDetail extends StaffTraining {
  players: StaffTrainingPlayer[];
  summary: Record<string, number | null>;
  permissions: { edit_session: boolean; record_attendance: boolean; edit_physical: boolean };
}

export type AttendanceRow = { player_id: string; status: AttendanceStatus } & Partial<Omit<StaffAttendance, "status" | "srpe">>;

export interface TrainingPayload {
  team_id?: string;
  starts_at?: string;
  duration_min?: number;
  type?: TrainingType;
  intensity?: Intensity;
  objective?: string | null;
  description?: string | null;
  location?: string | null;
  status?: TrainingStatus;
  exercises?: Exercise[] | null;
}

export interface GpsRow {
  line: number;
  player_id: string | null;
  player_name: string | null;
  jersey_number: number | null;
  status: AttendanceStatus | null;
  values: Record<string, number | null>;
  state: "ok" | "update" | "invalid" | "duplicate";
  errors: string[];
}

export interface GpsImportResult {
  applied: boolean;
  rows: GpsRow[];
  summary: { rows: number; valid: number; updates: number; invalid: number; duplicates: number; unknown_columns: string[] };
}

// ------------------------------------------------------------------ analyses
export interface StatisticsRow extends Record<string, number | string | null> {
  player_id: string;
  name: string;
  jersey_number: number | null;
  position: Position;
  position_group: string;
  team_name: string | null;
  photo: string | null;
}

export interface MatchSeriesRow {
  match_id: string;
  date: string;
  opponent: string;
  team_name: string | null;
  competition: string | null;
  goals_for: number;
  goals_against: number;
  result: MatchResult;
  shots: number;
  shots_on_target: number;
  pass_accuracy: number | null;
  duel_success: number | null;
  defensive_actions: number;
  xg: number | null;
}

export interface TeamRecord {
  played: number;
  wins: number;
  draws: number;
  losses: number;
  goals_for: number;
  goals_against: number;
  pass_accuracy: number | null;
  duel_success: number | null;
}

export interface StatisticsData {
  players: StatisticsRow[];
  matches: MatchSeriesRow[];
  by_position: { group: string; players: number; minutes: number; goals: number; assists: number; goals_per90: number | null; pass_accuracy: number | null; duel_success: number | null; defensive_actions_per90: number | null }[];
  team: TeamRecord;
  filters: { seasons: string[]; competitions: string[] };
}

export interface CompareData {
  period: (string | null)[];
  players: {
    player_id: string;
    name: string;
    position: Position;
    position_group: string;
    team_name: string | null;
    photo: string | null;
    jersey_number: number | null;
    totals: Record<string, number | null>;
    dimensions: (Pick<Dimension, "key" | "label" | "score" | "score_rule" | "status"> & { indicators: { key: string; label: string; value: number | null; unit: string }[] })[];
    ipg: { status: string; value: number | null; coverage: number; confidence: string | null; confidence_label: string | null; message: string };
  }[];
  rules: string[];
}

export interface PeriodsData {
  subject: string;
  periods: { a: [string, string]; b: [string, string] };
  rows: { key: string; a: number | null; b: number | null; delta: number | null }[];
}

export interface LoadPlayer {
  player_id: string;
  name: string;
  jersey_number: number | null;
  position: Position;
  team_name: string | null;
  acute_load: number | null;
  chronic_load: number | null;
  acwr: number | null;
  acwr_zone: AcwrZone;
  monotony: number | null;
  strain: number | null;
  sessions_28d: number;
  period_load: number | null;
  sessions: number;
  distance_km: number | null;
  sprints: number | null;
  accelerations: number | null;
  max_speed_kmh: number | null;
  avg_heart_rate: number | null;
  avg_rpe: number | null;
}

export interface LoadData {
  days: number;
  players: LoadPlayer[];
  daily: { date: string; acute: number | null; chronic: number | null; acwr: number | null; load: number | null }[];
  weekly: { week: string; load: number; sessions: number }[];
  heatmap: { days: string[]; rows: { player_id: string; name: string; values: (number | null)[] }[] };
  zones: Record<"low" | "optimal" | "watch" | "high" | "insufficient", number>;
  summary: { sessions: number; avg_acwr: number | null; total_distance_km: number | null; total_sprints: number | null; avg_week_load: number | null };
  rules: string[];
}

export type WellnessAvg = Partial<Record<"score" | "fatigue" | "sleep_hours" | "soreness" | "stress" | "mood" | "motivation", number | null>>;

export interface WellnessTeamData {
  date: string;
  players: {
    player_id: string;
    name: string;
    jersey_number: number | null;
    position: Position;
    team_name: string | null;
    entry: (WellnessEntry & { comment?: string | null }) | null;
    avg_7d: WellnessAvg;
    avg_30d: WellnessAvg;
    responses_7d: number;
  }[];
  missing: { player_id: string; name: string; last_answer: string | null }[];
  response_rate: number | null;
  participation_7d: number | null;
  series: ({ date: string; responses: number } & WellnessAvg)[];
  trend_7d: WellnessAvg;
  trend_30d: WellnessAvg;
  previous_7d: WellnessAvg;
  comments_visible: boolean;
  rules: string[];
}

export interface RecoveryTeamData {
  players: {
    player_id: string;
    name: string;
    jersey_number: number | null;
    position: Position;
    availability: StaffAvailability;
    last_date: string | null;
    score: number | null;
    zone: Zone | null;
    z_score: number | null;
    sleep_7d: number | null;
    fatigue_7d: number | null;
    fatigue_prev_7d: number | null;
    soreness_7d: number | null;
    acwr: number | null;
    acwr_zone: AcwrZone;
    signals: string[];
    status: "good" | "attention" | "watch";
  }[];
  counts: Record<"good" | "attention" | "watch", number>;
  rules: string[];
  disclaimer: string;
}

export type AlertLevel = "critical" | "attention" | "info";

export interface AlertItem {
  level: AlertLevel;
  category: string;
  player_id: string | null;
  player_name: string | null;
  title: string;
  detail: string;
  rule: string;
  link: string | null;
}

export interface AlertsData {
  items: AlertItem[];
  counts: Record<AlertLevel, number>;
  rules: string[];
}

export interface AvailabilityData {
  players: StaffPlayer[];
  counts: AvailabilityCounts;
  absences: StaffAbsence[];
  can_manage: boolean;
  can_medical: boolean;
}

export interface InjuryList {
  items: Injury[];
  summary: { active: number; injured: number; rehab: number; returning: number; overdue: number; days_out_total: number };
  rules: string[];
}

export interface AuditEntry {
  id: string;
  action: string;
  detail: string | null;
  created_at: string;
  user_email: string | null;
  player_name: string | null;
}

export interface OverviewData {
  filters: { team_id: string | null; season: string | null; days: number };
  kpis: { teams: number; players: number; available: number; limited: number; unavailable: number; matches: number; matches_played: number; matches_planned?: number; trainings: number; season_matches: number };
  /** Periode des statistiques historiques (bornes inclusives) ; la disponibilite reste celle du jour. */
  period?: { date_from: string; date_to: string; days: number; custom: boolean };
  next_match: StaffEvent | null;
  next_training: StaffEvent | null;
  upcoming: StaffEvent[];
  positions: Record<string, number>;
  unavailable: { player_id: string; name: string; team_name: string | null; status: StaffAvailabilityStatus; reason: string | null; label: string; since: string | null; until: string | null }[];
  recent_results: { match_id: string; date: string; opponent: string; team_name: string | null; goals_for: number; goals_against: number; result: MatchResult }[];
  activities: { id: string; action: string; entity_type: string; summary: string; created_at: string }[];
  sections: string[];
  performance?: { team: TeamRecord; matches: MatchSeriesRow[] };
  load?: { weekly: LoadData["weekly"]; daily: LoadData["daily"]; zones: LoadData["zones"]; summary: LoadData["summary"] };
  wellness?: { series: WellnessTeamData["series"]; response_rate: number | null; trend_7d: WellnessAvg; previous_7d: WellnessAvg; missing: number };
  alerts?: { counts: Record<AlertLevel, number>; items: AlertItem[] };
}

export interface AssistantScope {
  status: string;
  message: string;
  profile: StaffProfile;
  profile_label: string;
  teams: string[];
  allowed: { key: string; label: string }[];
  forbidden: { key: string; label: string }[];
  suggestions: string[];
  rules: string[];
}

export type InjuryPayload = Partial<Omit<Injury, "id" | "player_name" | "team_name" | "status_label" | "days_out" | "overdue" | "updated_at">>;

export interface InjuryFollowUpPayload {
  update_date: string;
  stage: InjuryStatus;
  note?: string | null;
  return_decision?: ReturnDecision | null;
  decided_by?: string | null;
}

export interface AbsencePayload {
  player_id?: string;
  type?: AbsenceType;
  start_date?: string;
  end_date?: string | null;
  note?: string | null;
}

// ------------------------------------------------------------------ appels
const BASE = "/staff-space";

async function get<T>(path: string, params?: Params): Promise<T> {
  const { data } = await api.get<T>(`${BASE}${path}`, { params: params ? clean(params) : undefined });
  return data;
}

export const staffApi = {
  me: () => get<StaffContextData>("/me"),
  overview: (params: Params) => get<OverviewData>("/overview", params),
  assistant: () => get<AssistantScope>("/assistant"),
  teams: () => get<StaffTeam[]>("/teams"),
  team: (id: string) => get<StaffTeamDetail>(`/teams/${id}`),
  players: (params: Params) => get<PlayerList>("/players", params),
  player: (id: string) => get<StaffPlayerDetail>(`/players/${id}`),
  calendar: (params: Params) => get<StaffEvent[]>("/calendar", params),

  matches: (params: Params) => get<MatchList>("/matches", params),
  match: (id: string) => get<StaffMatchDetail>(`/matches/${id}`),
  createMatch: async (body: MatchPayload) => (await api.post<StaffMatch>(`${BASE}/matches`, body)).data,
  updateMatch: async (id: string, body: MatchPayload) => (await api.patch<StaffMatch>(`${BASE}/matches/${id}`, body)).data,
  saveLineup: async (id: string, formation: string, rows: LineupRow[]) =>
    (await api.put<StaffMatchDetail>(`${BASE}/matches/${id}/lineup`, { formation, rows })).data,
  saveStats: async (id: string, rows: Record<string, unknown>[]) =>
    (await api.put<StaffMatchDetail>(`${BASE}/matches/${id}/stats`, { rows })).data,

  trainings: (params: Params) => get<TrainingList>("/trainings", params),
  training: (id: string) => get<StaffTrainingDetail>(`/trainings/${id}`),
  createTraining: async (body: TrainingPayload) => (await api.post<StaffTraining>(`${BASE}/trainings`, body)).data,
  updateTraining: async (id: string, body: TrainingPayload) => (await api.patch<StaffTraining>(`${BASE}/trainings/${id}`, body)).data,
  saveAttendance: async (id: string, rows: AttendanceRow[]) =>
    (await api.put<StaffTrainingDetail>(`${BASE}/trainings/${id}/attendance`, { rows })).data,
  gpsImport: async (id: string, csv: string, confirm: boolean) =>
    (await api.post<GpsImportResult>(`${BASE}/trainings/${id}/gps-import`, { csv, confirm }, { timeout: 60_000 })).data,

  statistics: (params: Params) => get<StatisticsData>("/statistics", params),
  performance: (id: string, periodDays: number) => get<Performance>(`/performance/players/${id}`, { period_days: periodDays }),
  ipgRanking: (params: Params) => get<IpgRanking>("/performance/ipg", params),
  compare: async (ids: string[], params: Params) => {
    const search = new URLSearchParams();
    ids.forEach((id) => search.append("player_ids", id));
    Object.entries(clean(params)).forEach(([key, value]) => search.append(key, String(value)));
    return (await api.get<CompareData>(`${BASE}/performance/compare?${search.toString()}`)).data;
  },
  periods: (params: Params) => get<PeriodsData>("/performance/periods", params),
  load: (params: Params) => get<LoadData>("/load", params),
  wellness: (params: Params) => get<WellnessTeamData>("/wellness", params),
  recovery: (params: Params) => get<RecoveryTeamData>("/recovery", params),
  alerts: (params: Params) => get<AlertsData>("/alerts", params),

  availability: (params: Params) => get<AvailabilityData>("/availability", params),
  createAbsence: async (body: AbsencePayload) => (await api.post<StaffAbsence>(`${BASE}/availability/absences`, body)).data,
  updateAbsence: async (id: string, body: AbsencePayload) => (await api.patch<StaffAbsence>(`${BASE}/availability/absences/${id}`, body)).data,

  injuries: (params: Params) => get<InjuryList>("/medical/injuries", params),
  injury: (id: string) => get<InjuryDetail>(`/medical/injuries/${id}`),
  createInjury: async (body: InjuryPayload) => (await api.post<InjuryDetail>(`${BASE}/medical/injuries`, body)).data,
  updateInjury: async (id: string, body: InjuryPayload) => (await api.patch<InjuryDetail>(`${BASE}/medical/injuries/${id}`, body)).data,
  addInjuryUpdate: async (id: string, body: InjuryFollowUpPayload) =>
    (await api.post<InjuryDetail>(`${BASE}/medical/injuries/${id}/updates`, body)).data,
  audit: () => get<AuditEntry[]>("/medical/audit"),

  notifications: (unreadOnly = false) => get<NotificationList>("/notifications", { unread_only: unreadOnly || undefined }),
  readNotification: async (id: string) => (await api.post(`${BASE}/notifications/${id}/read`)).data,
  readAllNotifications: async () => (await api.post(`${BASE}/notifications/read-all`)).data,
};

/** Rapports : chemin relatif a passer a downloadFile. */
export const reportPath = {
  player: (id: string) => `${BASE}/reports/players/${id}`,
  team: (id: string) => `${BASE}/reports/teams/${id}`,
  match: (id: string) => `${BASE}/reports/matches/${id}`,
  training: (id: string) => `${BASE}/reports/trainings/${id}`,
  load: () => `${BASE}/reports/load`,
  availability: () => `${BASE}/reports/availability`,
  gpsTemplate: () => `${BASE}/trainings/gps-template.csv`,
};

/** Contexte du membre du staff connecte (equipes, permissions, modules). */
export function useStaffContext() {
  const query = useQuery({ queryKey: ["staff", "me"], queryFn: staffApi.me, staleTime: 60_000 });
  const data = query.data;
  return {
    ...query,
    can: (capability: Capability) => Boolean(data?.capabilities.includes(capability)),
    hasModule: (module: StaffModule) => Boolean(data?.modules.includes(module)),
    teamOptions: (data?.teams ?? []).map((team) => ({ value: team.id, label: team.name })),
  };
}

// ------------------------------------------------------------------ libelles
export const injuryStatusLabels: Record<InjuryStatus, string> = {
  injured: "Blessé",
  rehab: "En réathlétisation",
  return_to_training: "Reprise de l’entraînement",
  fit: "Apte",
};

export const injuryStatusTones: Record<InjuryStatus, "red" | "amber" | "blue" | "green"> = {
  injured: "red",
  rehab: "amber",
  return_to_training: "blue",
  fit: "green",
};

export const severityLabels: Record<Injury["severity"], string> = { minor: "Légère", moderate: "Modérée", severe: "Sévère" };
export const contextLabels: Record<Injury["context"], string> = { training: "Entraînement", match: "Match", other: "Autre" };
export const sideLabels: Record<"left" | "right" | "both" | "none", string> = { left: "Gauche", right: "Droit", both: "Bilatéral", none: "Non applicable" };
export const decisionLabels: Record<ReturnDecision, string> = {
  not_cleared: "Non autorisé",
  cleared_training: "Autorisé à l’entraînement",
  cleared_match: "Autorisé à jouer",
};
export const alertLevelLabels: Record<AlertLevel, string> = { critical: "Critique", attention: "Attention", info: "Information" };
export const alertLevelTones: Record<AlertLevel, "red" | "amber" | "blue"> = { critical: "red", attention: "amber", info: "blue" };
export const recoveryStatusLabels = { good: "Bon état", attention: "Attention", watch: "À surveiller" } as const;
export const recoveryStatusTones = { good: "green", attention: "amber", watch: "red" } as const;
export const FORMATIONS = ["4-3-3", "4-4-2", "4-2-3-1", "3-5-2", "3-4-3", "5-3-2", "4-1-4-1"] as const;
