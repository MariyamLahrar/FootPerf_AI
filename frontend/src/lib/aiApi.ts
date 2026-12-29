import { api } from "./api";

/** Calcul a la demande : le premier appel charge les modeles (jusqu'a ~30 s a froid), d'ou un delai plus long. */
const AI_TIMEOUT = 90_000;

export type AiModuleName = "performance" | "profile" | "vigilance" | "fatigue";

export interface AiModule<T = object> {
  module: AiModuleName;
  status: string;
  available: boolean;
  message: string;
  computed_at: string;
  data: T;
  limits: string[];
  model: Record<string, unknown>;
}

export interface PerformanceData {
  match?: { id: string; opponent: string; kickoff_at: string; is_home: boolean; competition: string | null };
  history?: { previous_matches: number; window: number; team_form_prev5: number | null; team_form_matches: number };
  prediction?: number;
  band?: "supérieure" | "inférieure" | "proche";
  band_label?: string;
  reference?: { train_mean: number; train_sd: number; test_mae: number };
  warnings?: string[];
  imputed_inputs?: string[];
}

export interface ProfileTrait { variable: string; label: string; z: number; text: string; profile_mean: number | null }
export interface ProfileData {
  role?: string | null;
  position?: string | null;
  matches?: number;
  minutes?: number;
  period_days?: number;
  requirements?: { minutes: number; matches: number };
  profile?: string;
  distance?: number;
  distance_percentile?: number;
  distance_note?: string;
  traits?: ProfileTrait[];
  features?: Record<string, number>;
  warnings?: string[];
}

export interface VigilanceIndicator { key: string; label: string; value: number; zone?: string; zone_label?: string; z?: number | null; rule: string }
export interface VigilanceFlag { key: string; severity: string; message: string }
export interface VigilanceData {
  level?: "normal" | "vigilance" | "attention" | null;
  indicators?: VigilanceIndicator[];
  flags?: VigilanceFlag[];
  missing?: string[];
  warnings?: string[];
}

export interface FatigueFactor {
  variable: string;
  label: string;
  value: number;
  reference_median: number;
  z: number;
  contribution: number;
  contributing: boolean;
  direction: "defavorable" | "favorable" | "neutre" | null;
  explanation: string;
}
export interface FatigueData {
  level?: "habituel" | "ecart_inhabituel" | "ecart_marque" | "ecart_favorable" | null;
  score?: number | null;
  thresholds?: { unusual: number; marked: number };
  factors?: FatigueFactor[];
  evaluated_date?: string;
  evaluated_today?: boolean;
  window_days?: number;
  wellness_score?: number;
  missing?: string[];
  warnings?: string[];
}

export interface AiRecommendation {
  id: string;
  category: "charge" | "sommeil" | "recuperation" | "performance" | "profil";
  priority: "haute" | "moyenne" | "info";
  priority_reason: string;
  title: string;
  description: string;
  triggers: string[];
  sources: string[];
  source_labels: string[];
  computed_at: string;
}

export interface AiInsights {
  player: { id: string; name: string; position: string | null };
  computed_at: string;
  modules: Partial<{
    performance: AiModule<PerformanceData>;
    profile: AiModule<ProfileData>;
    vigilance: AiModule<VigilanceData>;
    fatigue: AiModule<FatigueData>;
  }>;
  recommendations: {
    computed_at: string;
    items: AiRecommendation[];
    rules: { id: string; priority: "attention" | "action" | "info"; title: string; message: string; rule: string; link: string | null }[];
    absorbed_rules: string[];
    engine: string;
    disclaimer: string;
  };
  access: { role: string; modules: AiModuleName[]; hidden_modules: AiModuleName[] };
}

export interface AiTeamOverview {
  computed_at: string;
  modules: AiModuleName[];
  players: {
    player: { id: string; name: string; position: string | null };
    profile: string | null;
    profile_status: string | null;
    fatigue_level: FatigueData["level"];
    fatigue_status: string | null;
    vigilance_level: VigilanceData["level"];
    vigilance_status: string | null;
  }[];
}

export interface AiAdminOverview {
  computed_at: string;
  status: { modules: Record<string, { artifact: string; present: boolean; loaded: boolean; error: string | null; load_seconds: number | null }>; versions: Record<string, string | null>; notes: string[] };
  players_analysed: number;
  profiles: Record<string, number>;
  profile_groups?: Record<string, Record<string, number>>;
  statuses: Record<string, Record<string, number>>;
  fatigue_levels: Record<string, number>;
  vigilance_levels: Record<string, number>;
}

async function get<T>(url: string, params?: Record<string, string | undefined>): Promise<T> {
  const response = await api.get<T>(url, { params, timeout: AI_TIMEOUT });
  return response.data;
}

export const aiApi = {
  me: () => get<AiInsights>("/ai/me"),
  staffPlayer: (playerId: string) => get<AiInsights>(`/ai/staff/players/${playerId}`),
  staffOverview: (teamId?: string) => get<AiTeamOverview>("/ai/staff/overview", { team_id: teamId || undefined }),
  adminPlayer: (playerId: string) => get<AiInsights>(`/ai/admin/players/${playerId}`),
  adminOverview: () => get<AiAdminOverview>("/ai/admin/overview"),
};
