import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import type { EChartsOption } from "echarts";
import {
  AlertTriangle,
  Bot,
  CalendarClock,
  ChevronDown,
  Database,
  Lock,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Table2,
} from "lucide-react";
import { Chart } from "../ui/Chart";
import {
  AssistantError,
  assistantApi,
  streamChat,
  type AnswerMode,
  type AssistantChart,
  type AssistantResult,
  type AssistantStatus,
} from "../../lib/assistantApi";
import "./assistant.css";

// ------------------------------------------------------------------ conversation partagee (panneau et page)
interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  text: string;
  results?: AssistantResult[];
  mode?: AnswerMode;
  notices?: string[];
  pending?: boolean;
  phase?: "prepare" | "write";
  error?: string;
  question?: string;
  timings?: { prepare_ms: number; first_token_ms?: number | null; total_ms: number };
  startedAt?: number;
}

const MAX_MESSAGES = 30; // historique affiche (limite)
const MAX_HISTORY = 4; // questions precedentes envoyees (reprise du joueur ou du sujet)
const CLIENT_TIMEOUT_MS = 180_000;

let messages: ChatMessage[] = [];
let controller: AbortController | null = null;
let nextId = 1;
const listeners = new Set<() => void>();

function setMessages(update: (current: ChatMessage[]) => ChatMessage[]) {
  messages = update(messages).slice(-MAX_MESSAGES);
  listeners.forEach((listener) => listener());
}

function patch(id: number, changes: Partial<ChatMessage> | ((m: ChatMessage) => Partial<ChatMessage>)) {
  setMessages((list) => list.map((m) => (m.id === id ? { ...m, ...(typeof changes === "function" ? changes(m) : changes) } : m)));
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function useConversation() {
  return useSyncExternalStore(subscribe, () => messages);
}

export function resetConversation() {
  controller?.abort();
  controller = null;
  setMessages(() => []);
}

async function ask(question: string, useLlm: boolean) {
  const history = messages.filter((m) => m.role === "user").map((m) => m.text).slice(-MAX_HISTORY);
  const userId = nextId++;
  const id = nextId++;
  setMessages((list) => [
    ...list,
    { id: userId, role: "user", text: question },
    { id, role: "assistant", text: "", pending: true, phase: "prepare", question, startedAt: Date.now(), notices: [] },
  ]);
  controller?.abort();
  const current = new AbortController();
  controller = current;
  const timer = window.setTimeout(() => current.abort("timeout"), CLIENT_TIMEOUT_MS);
  try {
    await streamChat(question, history, useLlm, (event) => {
      if (event.type === "meta") patch(id, { results: event.results, mode: event.mode, phase: "write" });
      else if (event.type === "token") patch(id, (m) => ({ text: m.text + event.text }));
      else if (event.type === "notice") patch(id, (m) => ({ notices: [...(m.notices ?? []), event.message] }));
      else if (event.type === "done") patch(id, { text: event.answer, mode: event.mode, timings: event.timings, pending: false });
    }, current.signal);
    patch(id, (m) => (m.pending ? { pending: false, error: "La réponse a été interrompue avant la fin." } : {}));
  } catch (error) {
    const aborted = current.signal.aborted;
    const reason = current.signal.reason;
    let message = "Le Coach Assistant est momentanément indisponible. Réessayez.";
    if (aborted && reason === "timeout") message = "Délai d'attente dépassé : la réponse a pris trop de temps. Réessayez ou reformulez plus simplement.";
    else if (aborted) message = "Génération arrêtée.";
    else if (error instanceof AssistantError) message = error.message;
    else if (error instanceof TypeError) message = "Serveur FootPerf injoignable. Vérifiez que l'API est démarrée.";
    patch(id, { pending: false, error: message });
  } finally {
    window.clearTimeout(timer);
    if (controller === current) controller = null;
  }
}

// ------------------------------------------------------------------ rendu du texte (sans HTML injecte)
function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? <strong key={i}>{part.slice(2, -2)}</strong> : <span key={i}>{part}</span>,
  );
}

function RichText({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let list: string[] = [];
  const flush = () => {
    if (list.length) blocks.push(<ul key={`l${blocks.length}`}>{list.map((item, i) => <li key={i}>{inline(item)}</li>)}</ul>);
    list = [];
  };
  text.split("\n").forEach((raw) => {
    const line = raw.trim();
    if (/^[-•*]\s+/.test(line)) list.push(line.replace(/^[-•*]\s+/, ""));
    else if (/^\d+[.)]\s+/.test(line)) list.push(line.replace(/^\d+[.)]\s+/, ""));
    else {
      flush();
      if (!line) return;
      if (/^_.*_$/.test(line)) blocks.push(<p key={`n${blocks.length}`} className="chat-note">{line.slice(1, -1)}</p>);
      else blocks.push(<p key={`p${blocks.length}`}>{inline(line.replace(/^#+\s*/, ""))}</p>);
    }
  });
  flush();
  return <div className="chat-rich">{blocks}</div>;
}

// ------------------------------------------------------------------ blocs de resultat
function chartOption(spec: AssistantChart): EChartsOption {
  const line = spec.type === "line";
  return {
    grid: { left: 40, right: 12, top: spec.series.length > 1 ? 30 : 14, bottom: 26, containLabel: false },
    tooltip: { trigger: "axis", valueFormatter: (v) => (v == null ? "non disponible" : String(v).replace(".", ",")) },
    legend: spec.series.length > 1 ? { top: 0, textStyle: { color: "#64748B", fontSize: 10.5 }, itemWidth: 10, itemHeight: 10 } : undefined,
    xAxis: { type: "category", data: spec.categories, axisLabel: { color: "#64748B", fontSize: 10, hideOverlap: true }, axisTick: { show: false },
             axisLine: { lineStyle: { color: "#E2E8F0" } } },
    yAxis: { type: "value", max: spec.y_max ?? undefined, axisLabel: { color: "#64748B", fontSize: 10 }, splitLine: { lineStyle: { color: "#F1F5F9" } } },
    series: spec.series.map((s, index) => ({
      name: s.name,
      type: spec.type,
      data: s.data,
      connectNulls: false,
      smooth: false,
      symbolSize: 7,
      barMaxWidth: 22,
      barGap: "15%",
      itemStyle: line ? undefined : { borderRadius: [4, 4, 0, 0] },
      lineStyle: line ? { width: 2 } : undefined,
      color: ["#10B981", "#3B82F6", "#F59E0B", "#8B5CF6"][index % 4],
    })),
  };
}

function cell(value: string | number | null) {
  if (value === null || value === undefined || value === "") return <span className="chat-missing">non disponible</span>;
  return typeof value === "number" ? String(value).replace(".", ",") : value;
}

function ResultBlock({ result, compact }: { result: AssistantResult; compact: boolean }) {
  const [tableOpen, setTableOpen] = useState(!compact);
  const option = useMemo(() => (result.chart ? chartOption(result.chart) : null), [result.chart]);
  if (result.status === "forbidden") return null;
  const hasValues = result.chart?.series.some((s) => s.data.some((v) => v !== null && v !== undefined));
  return (
    <section className="chat-result" aria-label={result.title}>
      <header>
        <strong>{result.title}</strong>
        {result.subject && <span>{result.subject === "vous" ? "Vos données" : result.subject}</span>}
      </header>
      {result.chart && option && (
        <figure className="chat-chart">
          <figcaption>{result.chart.title}</figcaption>
          <Chart option={option} height={compact ? 170 : 230} empty={!hasValues} emptyLabel="Aucune valeur disponible pour ce graphique." />
        </figure>
      )}
      {result.table && result.table.rows.length > 0 && (
        <div className="chat-table-wrap">
          <button type="button" className="chat-link" onClick={() => setTableOpen((v) => !v)} aria-expanded={tableOpen}>
            <Table2 size={12} /> {tableOpen ? "Masquer le tableau" : `Voir le tableau (${result.table.rows.length} lignes)`}
            <ChevronDown size={12} className={tableOpen ? "is-open" : ""} />
          </button>
          {tableOpen && (
            <div className="chat-table-scroll">
              <table className="chat-table">
                <thead><tr>{result.table.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                <tbody>{result.table.rows.map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j}>{cell(v)}</td>)}</tr>)}</tbody>
              </table>
            </div>
          )}
        </div>
      )}
      {result.notes.filter(Boolean).length > 0 && <p className="chat-limits"><AlertTriangle size={11} /> {result.notes.filter(Boolean).join(" ")}</p>}
      <footer className="chat-sources">
        <span><CalendarClock size={11} /> Données au {result.as_of}</span>
        {result.sources.map((s) => <span key={s}><Database size={11} /> {s}</span>)}
      </footer>
    </section>
  );
}

const MODE_LABELS: Record<AnswerMode, { label: string; title: string }> = {
  llm: { label: "Rédigé par qwen2.5:3b · chiffres vérifiés", title: "Texte rédigé localement par Ollama puis contrôlé : chaque nombre provient des données." },
  structured: { label: "Réponse structurée (données exactes)", title: "Faits issus directement des fonctions métier, sans rédaction par le modèle." },
  rules: { label: "Cadre de sécurité", title: "Réponse fixe : périmètre, refus ou précision demandée." },
};

function Elapsed({ since }: { since: number }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);
  return <>{Math.max(0, Math.round((now - since) / 1000))} s</>;
}

function AssistantBubble({ message, compact, onRetry }: { message: ChatMessage; compact: boolean; onRetry: (q: string) => void }) {
  const writing = message.pending && message.phase === "write" && message.text;
  return (
    <div className="chat-row">
      <span className="chat-avatar" aria-hidden="true"><Bot size={14} /></span>
      <div className="chat-bubble">
        {message.pending && !writing && (
          <div className="chat-typing" role="status">
            <i /><i /><i />
            <span>{message.phase === "prepare" ? "Lecture des données autorisées…" : "Rédaction locale en cours…"} {message.startedAt && <Elapsed since={message.startedAt} />}</span>
          </div>
        )}
        {message.text && <RichText text={message.text} />}
        {writing && <span className="chat-caret" aria-hidden="true" />}
        {message.notices?.map((n) => <p key={n} className="chat-notice"><AlertTriangle size={12} /> {n}</p>)}
        {message.error && (
          <div className="chat-error" role="alert">
            <AlertTriangle size={13} /> <span>{message.error}</span>
            {message.question && <button type="button" className="chat-link" onClick={() => onRetry(message.question!)}><RotateCcw size={12} /> Réessayer</button>}
          </div>
        )}
        {message.results?.map((r, i) => <ResultBlock key={`${r.tool}-${i}`} result={r} compact={compact} />)}
        {!message.pending && message.mode && (
          <div className="chat-meta" title={MODE_LABELS[message.mode].title}>
            {message.mode === "llm" ? <Sparkles size={11} /> : <ShieldCheck size={11} />} {MODE_LABELS[message.mode].label}
            {message.timings && <span> · {(message.timings.total_ms / 1000).toFixed(1).replace(".", ",")} s</span>}
          </div>
        )}
      </div>
    </div>
  );
}

function StatusPill({ status, loading }: { status?: AssistantStatus; loading: boolean }) {
  if (loading) return <small className="chat-status"><i className="is-wait" /> Vérification d'Ollama…</small>;
  const o = status?.ollama;
  if (!o?.reachable) return <small className="chat-status"><i className="is-off" /> Ollama indisponible · réponses structurées</small>;
  if (!o.installed) return <small className="chat-status"><i className="is-off" /> Modèle {o.model} absent · réponses structurées</small>;
  return <small className="chat-status"><i className={o.loaded ? "is-on" : "is-wait"} /> {o.model} local · {o.loaded ? "prêt" : "chargement à la première question"}</small>;
}

// ------------------------------------------------------------------ composant principal
export function CoachChat({ variant, onClose, headerExtra }: { variant: "panel" | "page"; onClose?: () => void; headerExtra?: ReactNode }) {
  const conversation = useConversation();
  const status = useQuery({ queryKey: ["assistant", "status"], queryFn: assistantApi.status, staleTime: 30_000, refetchOnWindowFocus: false });
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const warmed = useRef(false);
  const busy = conversation.some((m) => m.pending);
  const llmReady = Boolean(status.data?.ollama.reachable && status.data?.ollama.installed);
  const maxLength = status.data?.settings.max_message ?? 500;

  useEffect(() => {
    // chargement du modele en memoire des l'ouverture (aucune generation)
    if (!warmed.current && status.data?.ollama.reachable && status.data.ollama.installed && !status.data.ollama.loaded) {
      warmed.current = true;
      assistantApi.warmup().then(() => status.refetch()).catch(() => undefined);
    }
  }, [status.data, status]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [conversation]);

  const send = useCallback((text: string) => {
    const question = text.trim().slice(0, maxLength);
    if (!question || busy) return;
    setDraft("");
    void ask(question, llmReady).then(() => {
      if (!status.data?.ollama.loaded) void status.refetch();
    });
  }, [busy, llmReady, maxLength, status]);

  const compact = variant === "panel";
  return (
    <div className={`chat chat-${variant}`}>
      <header className="chat-head">
        <span className="coach-avatar"><Bot size={18} /></span>
        <div className="coach-head-copy">
          <strong>Coach Assistant{status.data ? ` · ${status.data.profile_label}` : ""}</strong>
          <StatusPill status={status.data} loading={status.isLoading} />
        </div>
        {headerExtra}
        <button type="button" className="icon-button" onClick={resetConversation} disabled={!conversation.length} aria-label="Nouvelle conversation" title="Nouvelle conversation">
          <RotateCcw size={16} />
        </button>
        {onClose && (
          <button type="button" className="icon-button" aria-label="Fermer le Coach Assistant" onClick={onClose}>
            <span aria-hidden="true">✕</span>
          </button>
        )}
      </header>

      <div className="chat-messages" ref={scrollRef} aria-live="polite">
        {!conversation.length && (
          <div className="chat-welcome">
            <p>
              Posez une question sur vos données FootPerf. Les réponses s'appuient uniquement sur les données autorisées pour votre profil,
              avec leurs sources et leur date ; les résultats IA restent expérimentaux.
            </p>
            {status.data && !llmReady && (
              <p className="chat-notice"><AlertTriangle size={12} /> Ollama n'est pas disponible : l'assistant répond avec les données structurées, sans rédaction.</p>
            )}
            {status.isError && <p className="chat-notice"><AlertTriangle size={12} /> Impossible de joindre le Coach Assistant.</p>}
            {status.data && (
              <>
                <p className="chat-section-title"><Sparkles size={12} /> Questions suggérées</p>
                <div className="coach-suggestions">
                  {status.data.suggestions.map((s) => (
                    <button key={s} type="button" className="coach-suggestion" onClick={() => send(s)}>{s}</button>
                  ))}
                </div>
                {!compact && (
                  <details className="chat-scope">
                    <summary><Lock size={12} /> Périmètre de votre profil</summary>
                    <ul>{status.data.capabilities.map((c) => <li key={c}>{c}</li>)}</ul>
                    <p>Jamais transmis à l'assistant : {status.data.excluded.join(" ; ")}.</p>
                  </details>
                )}
              </>
            )}
          </div>
        )}
        {conversation.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="chat-row is-user"><div className="chat-bubble is-user">{m.text}</div></div>
          ) : (
            <AssistantBubble key={m.id} message={m} compact={compact} onRetry={send} />
          ),
        )}
      </div>

      <form className="coach-input" onSubmit={(e) => { e.preventDefault(); send(draft); }}>
        <textarea
          ref={inputRef}
          rows={1}
          value={draft}
          maxLength={maxLength}
          placeholder="Votre question (Entrée pour envoyer)"
          aria-label="Question pour le Coach Assistant"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(draft);
            }
          }}
        />
        {busy ? (
          <button type="button" className="chat-stop" onClick={() => controller?.abort()} aria-label="Arrêter la génération" title="Arrêter">
            <Square size={14} />
          </button>
        ) : (
          <button type="submit" disabled={!draft.trim()} aria-label="Envoyer la question"><Send size={16} /></button>
        )}
      </form>
      <div className="coach-foot">
        Modèle local, aucune donnée envoyée hors de ce poste. Pas de diagnostic médical ni de prescription. Historique limité aux {MAX_MESSAGES} derniers messages.
      </div>
    </div>
  );
}
