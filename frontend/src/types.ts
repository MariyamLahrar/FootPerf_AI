export type UserRole = "admin" | "staff" | "player";

export interface User {
  id: string;
  email: string;
  first_name: string | null;
  last_name: string | null;
  role: UserRole;
  is_active: boolean;
  must_change_password: boolean;
  last_login_at: string | null;
  created_at: string;
  /** Compte STAFF : sous-role interne et equipes affectees. */
  staff_profile?: string | null;
  staff_profile_label?: string | null;
  staff_member_id?: string | null;
  staff_teams?: string[];
}

export interface UserDetail extends User {
  updated_at: string;
  linked_profile: "staff" | "player" | null;
  linked_profile_id: string | null;
  linked_profile_name: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Ref {
  id: string;
  name: string;
}

export interface DashboardSummary {
  role: "staff" | "player";
  kpis: Record<string, never>;
  empty_message: string;
}

export interface ApiErrorResponse {
  error?: {
    code?: string;
    message?: string;
    details?: { field: string; message: string }[] | null;
  };
}

// ------------------------------------------------------------------ domaine sportif
export type Position = "GK" | "CB" | "LB" | "RB" | "DM" | "CM" | "AM" | "LW" | "RW" | "ST";
export type StaffProfile = "coach" | "physical_trainer" | "performance_analyst" | "medical";
export type StaffStatus = "active" | "inactive" | "archived";
export type TeamStatus = "active" | "archived";
export type RecordStatus = "active" | "archived";
export type SportStatus = "professional" | "amateur" | "academy" | "loaned";
export type StrongFoot = "left" | "right" | "both";
export type AbsenceType = "medical" | "suspension" | "authorized" | "international" | "personal";
export type MatchStatus = "scheduled" | "played" | "postponed" | "cancelled";
export type MatchResult = "W" | "D" | "L";
export type TrainingType = "technical" | "tactical" | "physical" | "recovery" | "match_prep";
export type Intensity = "low" | "medium" | "high";
export type TrainingStatus = "planned" | "completed" | "cancelled";
export type AttendanceStatus = "present" | "late" | "absent" | "excused";

export interface Team {
  id: string;
  name: string;
  logo: string | null;
  category: string;
  season: string;
  competition: string | null;
  description: string | null;
  status: TeamStatus;
  is_demo: boolean;
  players_count: number;
  staff_count: number;
  created_at: string;
}

export interface StaffMember {
  id: string;
  first_name: string;
  last_name: string;
  email: string | null;
  phone: string | null;
  profile: StaffProfile;
  responsibilities: string | null;
  user_id: string | null;
  user_email: string | null;
  status: StaffStatus;
  is_demo: boolean;
  teams: Ref[];
  created_at: string;
}

export interface Availability {
  status: "available" | "unavailable";
  reason: AbsenceType | null;
  until: string | null;
}

export interface Player {
  id: string;
  first_name: string;
  last_name: string;
  photo: string | null;
  birth_date: string | null;
  nationality: string | null;
  jersey_number: number | null;
  primary_position: Position;
  secondary_position: Position | null;
  strong_foot: StrongFoot | null;
  height_cm: number | null;
  weight_kg: number | null;
  team_id: string | null;
  team_name: string | null;
  joined_at: string | null;
  sport_status: SportStatus;
  status: RecordStatus;
  user_id: string | null;
  user_email: string | null;
  age: number | null;
  availability: Availability;
  is_demo: boolean;
  created_at: string;
}

export interface Absence {
  id: string;
  player_id: string;
  player_name: string;
  team_name: string | null;
  type: AbsenceType;
  start_date: string;
  end_date: string | null;
  note: string | null;
  is_active: boolean;
  confidential: boolean;
}

export interface Match {
  id: string;
  team_id: string;
  team_name: string;
  opponent: string;
  kickoff_at: string;
  venue: string | null;
  competition: string | null;
  season: string;
  is_home: boolean;
  goals_for: number | null;
  goals_against: number | null;
  status: MatchStatus;
  notes: string | null;
  result: MatchResult | null;
  participants: number;
  archived_at: string | null;
  is_demo: boolean;
}

export const STAT_KEYS = [
  "minutes", "goals", "assists", "shots", "shots_on_target", "passes_attempted", "passes_completed",
  "dribbles_attempted", "dribbles_completed", "duels", "duels_won", "tackles", "interceptions", "fouls",
  "yellow_cards", "red_cards",
] as const;
export type StatKey = (typeof STAT_KEYS)[number];

export type PlayerStatInput = {
  player_id: string;
  is_starter: boolean;
  position: Position | null;
  xg: number | null;
  xa: number | null;
} & Record<StatKey, number>;

export interface Derived {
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

export interface PlayerStat extends PlayerStatInput {
  player_name: string;
  jersey_number: number | null;
  primary_position: Position;
  derived: Derived;
}

export interface MatchDetail extends Match {
  stats: PlayerStat[];
  totals: Record<string, number | null>;
}

export interface Training {
  id: string;
  team_id: string;
  team_name: string;
  starts_at: string;
  duration_min: number;
  type: TrainingType;
  intensity: Intensity;
  objective: string | null;
  description: string | null;
  location: string | null;
  status: TrainingStatus;
  participants: number;
  present: number;
  total_load: number | null;
  archived_at: string | null;
  is_demo: boolean;
}

export interface AttendanceInput {
  player_id: string;
  status: AttendanceStatus;
  minutes: number | null;
  distance_km: number | null;
  max_speed_kmh: number | null;
  sprints: number | null;
  accelerations: number | null;
  rpe: number | null;
}

export interface Attendance extends AttendanceInput {
  player_name: string;
  jersey_number: number | null;
  primary_position: Position;
  srpe: number | null;
}

export interface TrainingDetail extends Training {
  attendance: Attendance[];
  summary: Record<string, number | null>;
}

export interface TeamDetail {
  team: Team;
  players: Player[];
  staff: StaffMember[];
  matches: Match[];
  trainings: Training[];
  record: { played: number; wins: number; draws: number; losses: number; goals_for: number; goals_against: number };
}

export interface SeasonTotals extends Partial<Derived> {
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
}

export interface TrainingTotals {
  training_sessions: number;
  training_attendance_rate: number | null;
  training_load: number;
  training_distance_km: number;
  top_speed_kmh: number | null;
  avg_rpe: number | null;
}

export interface PlayerDetail {
  player: Player;
  season_totals: SeasonTotals | null;
  training_totals: TrainingTotals | null;
  matches: {
    match_id: string;
    kickoff_at: string;
    opponent: string;
    is_home: boolean;
    competition: string | null;
    score: string | null;
    result: MatchResult | null;
    is_starter: boolean;
    minutes: number;
    goals: number;
    assists: number;
    shots: number;
    passes_completed: number;
    passes_attempted: number;
    xg: number | null;
    yellow_cards: number;
    red_cards: number;
    derived: Derived;
  }[];
  trainings: {
    session_id: string;
    starts_at: string;
    type: TrainingType;
    intensity: Intensity;
    status: AttendanceStatus;
    minutes: number | null;
    distance_km: number | null;
    max_speed_kmh: number | null;
    sprints: number | null;
    rpe: number | null;
    srpe: number | null;
  }[];
  absences: Absence[];
}

export type PerformanceRow = Partial<SeasonTotals> &
  Partial<TrainingTotals> & {
    player_id: string;
    name: string;
    photo: string | null;
    team_name: string | null;
    position: Position;
    position_group: string;
    jersey_number: number | null;
    availability: "available" | "unavailable";
    matches: number;
    minutes: number;
  };

export interface AvailabilitySummary {
  total: number;
  available: number;
  unavailable: number;
  availability_rate: number | null;
  by_reason: Record<AbsenceType, number>;
  players: Player[];
}

export interface AdminDashboardData {
  kpis: {
    players: number;
    teams: number;
    staff: number;
    matches: number;
    matches_played: number;
    trainings: number;
    trainings_completed?: number;
    trainings_planned?: number;
    trainings_cancelled?: number;
    active_accounts: number;
    availability_rate: number | null;
    unavailable_players: number;
  };
  /** Portee des indicateurs (comptes et activite toujours globaux) et nature des donnees. */
  scope?: { filtered: boolean; global_kpis: string[]; availability: string; data_label: string };
  charts: {
    positions: { label: string; value: number }[];
    teams: { label: string; value: number }[];
    results: { date: string; opponent: string; team: string; goals_for: number; goals_against: number; result: MatchResult }[];
    availability: { label: string; value: number }[];
    training_load: { week: string; avg_player_load: number; sessions: number }[];
    accounts: { role: UserRole; value: number }[];
    monthly: { month: string; matches: number; trainings: number }[];
  };
  recent_logins: { id: string; name: string; email: string; role: UserRole; staff_profile_label?: string | null; last_login_at: string }[];
  attention: { level: "attention" | "info"; title: string; detail?: string; link?: string }[];
  upcoming_matches: Match[];
  upcoming_trainings: Training[];
  recent_activity: {
    id: string;
    action: string;
    entity_type: string;
    entity_id: string | null;
    summary: string;
    created_at: string;
    actor: string | null;
  }[];
  filters: { seasons: string[]; teams: { id: string; name: string; season: string }[] };
}
