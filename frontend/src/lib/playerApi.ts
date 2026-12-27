import { api } from "./api";
import { clean, type Params } from "./adminApi";
import type { AttendanceStatus, Intensity, Match, MatchResult, Player, Position, TrainingStatus, TrainingType } from "../types";

// ------------------------------------------------------------------ types de l'espace PLAYER
export type Trend = "up" | "down" | "stable" | null;
export type Zone = "good" | "watch" | "alert";
export type AcwrZone = "low" | "optimal" | "watch" | "high" | null;

export interface PlayerProfile extends Player {
  position_group: string;
  team_season: string | null;
  team_category: string | null;
  editable_fields: string[];
}

export interface DerivedStats {
  pass_accuracy: number | null;
  shot_accuracy: number | null;
  conversion_rate: number | null;
  dribble_success: number | null;
  duel_success: number | null;
  goal_contributions: number | null;
  goals_per90: number | null;
  assists_per90: number | null;
  xg_per90: number | null;
  xa_per90: number | null;
  defensive_actions_per90: number | null;
}

export interface StatLine {
  match_id: string;
  kickoff_at: string;
  opponent: string;
  competition: string | null;
  season: string;
  is_home: boolean;
  team_name: string | null;
  goals_for: number | null;
  goals_against: number | null;
  result: MatchResult | null;
  is_starter: boolean;
  position: Position | null;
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
  derived: DerivedStats;
}

export interface StatTotals extends DerivedStats {
  matches: number;
  starts: number;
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
  shots_per90: number | null;
  cards: number;
}

export type ComparisonBlock = Record<string, number | null>;

export interface Statistics {
  totals: StatTotals;
  matches: StatLine[];
  /** Null tant qu'il n'y a pas assez de matchs pour comparer deux periodes. */
  comparison: { window: number; recent: ComparisonBlock; previous: ComparisonBlock; trends: Record<string, Trend> } | null;
  position_group: string;
  focus: string[];
  filters: { seasons: string[]; competitions: string[] };
}

export interface PlayerMatch extends Match {
  participated: boolean;
  my_stats: { minutes: number; is_starter: boolean; goals: number; assists: number; yellow_cards: number; red_cards: number } | null;
}

export interface PlayerMatches {
  items: PlayerMatch[];
  competitions: string[];
  summary: { upcoming: number; participated: number; wins: number; draws: number; losses: number; minutes: number };
}

export interface PlayerMatchDetail extends Match {
  my_stats: StatLine | null;
  team_totals: Record<string, number | null> | null;
}

export interface LoadSummary {
  acute_load: number | null;
  chronic_load: number | null;
  acwr: number | null;
  acwr_zone: AcwrZone;
  monotony: number | null;
  strain: number | null;
  sessions_28d: number;
}

export interface TrainingItem {
  id: string;
  team_name: string | null;
  starts_at: string;
  duration_min: number;
  type: TrainingType;
  intensity: Intensity;
  objective: string | null;
  program: string | null;
  location: string | null;
  status: TrainingStatus;
  attendance: {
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
  } | null;
  self_report: { rpe: number; comment: string | null; updated_at?: string } | null;
  load: number | null;
  load_source: "official" | "self" | null;
  can_report_rpe: boolean;
  rpe_locked_reason: string | null;
}

export interface WeekLoad {
  week: string;
  load: number;
  sessions: number;
  wellness?: number | null;
}

export interface PlayerTrainings {
  items: TrainingItem[];
  summary: LoadSummary & {
    upcoming: number;
    completed: number;
    attendance_rate: number | null;
    avg_distance_km: number | null;
    top_speed_kmh: number | null;
    avg_rpe: number | null;
    pending_rpe: number;
  };
  weekly_load: WeekLoad[];
  rules: string[];
}

export interface WellnessValues {
  sleep_hours: number;
  sleep_quality: number;
  fatigue: number;
  stress: number;
  mood: number;
  soreness: number;
  motivation: number;
  comment: string | null;
}

export interface WellnessEntry extends WellnessValues {
  id: string;
  entry_date: string;
  score: number;
  zone: Zone;
  z_score: number | null;
  flags: string[];
  updated_at: string;
}

export type WellnessAverages = Partial<Record<keyof WellnessValues | "score", number | null>>;

export interface WellnessOverview {
  today: string;
  today_entry: WellnessEntry | null;
  entries: WellnessEntry[];
  averages_7d: WellnessAverages;
  averages_period: WellnessAverages;
  completed_days: number;
  period_days: number;
  streak: number;
  rules: string[];
}

export interface RuleMessage {
  level: "attention" | "info" | "positive";
  title: string;
  message: string;
  rule: string;
}

export interface Recovery {
  series: { date: string; sleep_hours: number | null; sleep_quality: number | null; fatigue: number | null; soreness: number | null; stress: number | null; score: number | null; load: number | null }[];
  trends: Record<string, { recent: number | null; previous: number | null; trend: Trend; meaning: "better" | "worse" | "stable" | null }>;
  load: LoadSummary;
  availability: { status: string; absence: { type: string; start_date: string; end_date: string | null } | null };
  messages: RuleMessage[];
  latest: WellnessEntry | null;
  rules: string[];
  disclaimer: string;
}

export interface Indicator {
  key: string;
  label: string;
  value: number | null;
  unit: string;
  previous: number | null;
  trend: Trend;
}

export type DimensionStatus = "evaluated" | "not_evaluated" | "restricted";
export type KpiMethod = "reference" | "team" | "absolute" | "zone";

/** KPI note sur 100 : methode et regle explicites (centile de reference, effectif, pourcentage, zone). */
export interface Kpi {
  key: string;
  label: string;
  value: number | null;
  unit: string;
  score: number | null;
  method: KpiMethod;
  rule: string;
  experimental: boolean;
}

export interface Dimension {
  key: string;
  label: string;
  indicators: Indicator[];
  score: number | null;
  score_rule: string | null;
  previous_score: number | null;
  available: boolean;
  status: DimensionStatus;
  kpis: Kpi[];
  kpis_scored: number;
  kpis_required: number;
  kpis_total: number;
  experimental: boolean;
}

export type IpgStatus = "complete" | "partial" | "not_computed";

export interface IpgHistoryPoint {
  start: string;
  end: string;
  value: number | null;
  status: IpgStatus;
  coverage: number;
  confidence: string | null;
  dimensions: Record<string, number | null>;
}

export interface Ipg {
  available: boolean;
  value: number | null;
  message: string;
  status: IpgStatus;
  role: string | null;
  role_label?: string;
  coverage: number;
  confidence: "high" | "medium" | "low" | null;
  confidence_label: string | null;
  weights: Record<string, number>;
  contributions: { key: string; label: string; score: number; weight: number; effective_weight: number; contribution: number }[];
  missing: { key: string; label: string; status: DimensionStatus; weight: number }[];
  min_coverage?: number;
  min_performance_dimensions?: number;
  previous_value: number | null;
  previous_status: IpgStatus;
  history: IpgHistoryPoint[];
  history_window_days: number;
  provisional_weights: boolean;
  disclaimer: string;
}

export interface IpgRankingRow {
  player_id: string;
  name: string;
  photo: string | null;
  jersey_number: number | null;
  team_name: string | null;
  position: string;
  position_group: string;
  role: string | null;
  ipg: number | null;
  status: IpgStatus;
  coverage: number;
  confidence: string | null;
  confidence_label: string | null;
  dimensions: Record<string, number | null>;
  dimension_status: Record<string, DimensionStatus>;
  rank: number | null;
  position_group_mean: number | null;
}

export interface IpgRanking {
  period: string[];
  players: IpgRankingRow[];
  visible_dimensions: string[];
}

export interface Performance {
  period_days: number;
  periods: { recent: string[]; previous: string[] };
  dimensions: Dimension[];
  strengths: { dimension: string; score: number; rule: string }[];
  improvements: { dimension: string; score: number; rule: string }[];
  trends: { dimension: string; indicator: string; trend: Trend; value: number | null; previous: number | null; unit: string }[];
  best: { label: string; value: string; date: string; context: string }[];
  match_series: { date: string; opponent: string; minutes: number; pass_accuracy: number | null; duel_success: number | null; contributions: number; xg: number | null }[];
  weekly_series: WeekLoad[];
  rules: string[];
  ipg: Ipg;
  position: string;
  role: string | null;
}

export type GoalCategory = "technical" | "physical" | "attendance" | "wellness" | "other";
export type GoalMetric =
  | "pass_accuracy"
  | "goals"
  | "assists"
  | "minutes"
  | "training_attendance"
  | "sleep_hours"
  | "wellness_score"
  | "wellness_streak"
  | "manual";
export type GoalStatus = "active" | "achieved" | "archived";

export interface Goal {
  id: string;
  title: string;
  category: GoalCategory;
  metric: GoalMetric;
  unit: string;
  target_value: number;
  manual_value: number | null;
  current_value: number | null;
  progress: number | null;
  start_date: string;
  deadline: string;
  days_left: number;
  status: GoalStatus;
  achieved_at: string | null;
  is_demo: boolean;
}

export interface Recommendation {
  id: string;
  priority: "attention" | "action" | "info";
  title: string;
  message: string;
  rule: string;
  link: string | null;
  source: "rules";
}

export interface NotificationItem {
  id: string;
  kind: string;
  title: string;
  body: string | null;
  link: string | null;
  created_at: string;
  read_at: string | null;
}

export interface NotificationList {
  items: NotificationItem[];
  unread: number;
  total: number;
}

export interface Activity {
  kind: string;
  date: string;
  title: string;
  detail: string;
  link: string | null;
}

export interface PlayerDashboard {
  profile: PlayerProfile;
  season: string | null;
  kpis: {
    matches: number;
    starts: number;
    minutes: number;
    goals: number;
    assists: number;
    xg: number | null;
    pass_accuracy: number | null;
    duel_success: number | null;
    defensive_actions_per90: number | null;
    shot_accuracy: number | null;
    trainings_completed: number;
    training_attendance_rate: number | null;
    acute_load: number | null;
    acwr: number | null;
    acwr_zone: AcwrZone;
    fatigue: number | null;
    fatigue_date: string | null;
    wellness_score: number | null;
    ipg: number | null;
  };
  position_group: string;
  focus: string[];
  charts: {
    matches: StatLine[];
    weekly_load: WeekLoad[];
    wellness: { date: string; fatigue: number | null; score: number | null; sleep_hours: number | null }[];
    dimensions: { key: string; label: string; score: number | null; previous_score: number | null; status: DimensionStatus }[];
  };
  next_match: Match | null;
  next_training: TrainingItem | null;
  last_results: Match[];
  activities: Activity[];
  wellness_today: boolean;
  notifications: NotificationList;
  recommendations: Recommendation[];
  ipg: Ipg;
  generated_at: string;
}

export interface AssistantInfo {
  available: boolean;
  message: string;
  scopes: string[];
}

// ------------------------------------------------------------------ appels
async function get<T>(url: string, params?: Params): Promise<T> {
  const { data } = await api.get<T>(url, { params: clean(params) });
  return data;
}

async function send<T>(method: "post" | "put" | "patch", url: string, body?: unknown): Promise<T> {
  const { data } = await api.request<T>({ method, url, data: body });
  return data;
}

const base = "/player/me";

export const playerApi = {
  profile: () => get<PlayerProfile>(`${base}/profile`),
  updateProfile: (body: { photo?: string | null; birth_date?: string | null; nationality?: string | null }) =>
    send<PlayerProfile>("patch", `${base}/profile`, body),
  dashboard: () => get<PlayerDashboard>(`${base}/dashboard`),
  statistics: (params?: Params) => get<Statistics>(`${base}/statistics`, params),
  matches: (params?: Params) => get<PlayerMatches>(`${base}/matches`, params),
  match: (id: string) => get<PlayerMatchDetail>(`${base}/matches/${id}`),
  trainings: (params?: Params) => get<PlayerTrainings>(`${base}/trainings`, params),
  reportRpe: (id: string, body: { rpe: number; comment: string | null }) => send<TrainingItem>("put", `${base}/trainings/${id}/rpe`, body),
  wellness: (days = 30) => get<WellnessOverview>(`${base}/wellness`, { days }),
  saveWellness: (body: WellnessValues) => send<{ created: boolean; entry: WellnessEntry }>("put", `${base}/wellness/today`, body),
  recovery: () => get<Recovery>(`${base}/recovery`),
  performance: (period_days = 45) => get<Performance>(`${base}/performance`, { period_days }),
  goals: () => get<Goal[]>(`${base}/goals`),
  createGoal: (body: unknown) => send<Goal>("post", `${base}/goals`, body),
  updateGoal: (id: string, body: unknown) => send<Goal>("patch", `${base}/goals/${id}`, body),
  recommendations: () => get<{ items: Recommendation[]; ai: { available: boolean; message: string } }>(`${base}/recommendations`),
  notifications: (params?: Params) => get<NotificationList>(`${base}/notifications`, params),
  readNotification: (id: string) => send<NotificationItem>("post", `${base}/notifications/${id}/read`),
  readAllNotifications: () => send<{ updated: number }>("post", `${base}/notifications/read-all`),
  assistant: () => get<AssistantInfo>(`${base}/assistant`),
};

// ------------------------------------------------------------------ libelles
export const goalCategoryLabels: Record<GoalCategory, string> = {
  technical: "Technique",
  physical: "Physique",
  attendance: "Assiduité",
  wellness: "Bien-être",
  other: "Autre",
};

export const goalMetricLabels: Record<GoalMetric, string> = {
  pass_accuracy: "Précision des passes (%)",
  goals: "Buts marqués",
  assists: "Passes décisives",
  minutes: "Minutes jouées",
  training_attendance: "Présence aux entraînements (%)",
  sleep_hours: "Sommeil moyen (h)",
  wellness_score: "Score de bien-être moyen (5–25)",
  wellness_streak: "Questionnaires complétés",
  manual: "Suivi manuel",
};

export const goalStatusLabels: Record<GoalStatus, string> = { active: "En cours", achieved: "Atteint", archived: "Archivé" };

export const zoneLabels: Record<Zone, string> = { good: "Bon", watch: "À surveiller", alert: "Bas" };
export const zoneTones: Record<Zone, "green" | "amber" | "red"> = { good: "green", watch: "amber", alert: "red" };

export const acwrZoneLabels: Record<Exclude<AcwrZone, null>, string> = {
  low: "Charge basse",
  optimal: "Zone optimale",
  watch: "À surveiller",
  high: "Charge élevée",
};
export const acwrZoneTones: Record<Exclude<AcwrZone, null>, "blue" | "green" | "amber" | "red"> = {
  low: "blue",
  optimal: "green",
  watch: "amber",
  high: "red",
};

export const wellnessFlagLabels: Record<string, string> = {
  fatigue: "Fatigue élevée",
  stress: "Stress élevé",
  soreness: "Douleurs élevées",
  sleep: "Sommeil insuffisant",
  mood: "Humeur basse",
};
