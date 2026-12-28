import { api, getAccessToken, refreshAccessToken } from "./api";

const baseURL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api";

export interface AssistantChart {
  type: "line" | "bar";
  title: string;
  categories: string[];
  series: { name: string; data: (number | null)[] }[];
  y_max?: number | null;
}

export interface AssistantResult {
  tool: string;
  title: string;
  status: "ok" | "empty" | "forbidden";
  notes: string[];
  table: { columns: string[]; rows: (string | number | null)[][] } | null;
  chart: AssistantChart | null;
  sources: string[];
  as_of: string;
  subject?: string | null;
}

export type AnswerMode = "llm" | "structured" | "rules";

export interface AssistantStatus {
  ollama: { model: string; reachable: boolean; installed: boolean; loaded: boolean; version: string | null; busy: boolean };
  role: string;
  profile: string;
  profile_label: string;
  suggestions: string[];
  capabilities: string[];
  excluded: string[];
  settings: { num_ctx: number; num_predict: number; max_message: number; max_history: number; first_token_timeout_s: number; total_timeout_s: number };
}

export type AssistantEvent =
  | { type: "meta"; kind: string; route: string; tool: string | null; results: AssistantResult[]; mode: AnswerMode; prepare_ms: number }
  | { type: "token"; text: string }
  | { type: "notice"; level: "info" | "warning"; message: string }
  | { type: "done"; answer: string; mode: AnswerMode; replaced?: boolean; timings: { prepare_ms: number; first_token_ms?: number | null; total_ms: number } };

export class AssistantError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message);
  }
}

export const assistantApi = {
  status: () => api.get<AssistantStatus>("/assistant/status", { timeout: 10_000 }).then((r) => r.data),
  warmup: () => api.post<{ loaded: boolean }>("/assistant/warmup", null, { timeout: 100_000 }).then((r) => r.data),
};

async function post(body: unknown, signal: AbortSignal, retry = true): Promise<Response> {
  const token = getAccessToken();
  const response = await fetch(`${baseURL}/assistant/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    credentials: "include",
    body: JSON.stringify(body),
    signal,
  });
  if (response.status === 401 && retry) {
    await refreshAccessToken();
    return post(body, signal, false);
  }
  return response;
}

/** Diffuse la reponse (NDJSON). Les valeurs des tableaux et graphiques viennent du backend. */
export async function streamChat(
  message: string,
  history: string[],
  useLlm: boolean,
  onEvent: (event: AssistantEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await post({ message, history, use_llm: useLlm }, signal);
  if (!response.ok || !response.body) {
    let detail = `Erreur ${response.status}`;
    try {
      const data = await response.json();
      detail = data?.error?.message ?? data?.detail?.[0]?.msg ?? data?.message ?? detail;
    } catch {
      /* corps non JSON */
    }
    throw new AssistantError(detail, response.status);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index = buffer.indexOf("\n");
    while (index >= 0) {
      const line = buffer.slice(0, index).trim();
      buffer = buffer.slice(index + 1);
      if (line) onEvent(JSON.parse(line) as AssistantEvent);
      index = buffer.indexOf("\n");
    }
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer) as AssistantEvent);
}
