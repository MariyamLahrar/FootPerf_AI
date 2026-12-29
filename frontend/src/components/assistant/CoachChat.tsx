import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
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
import { assistantApi, type AnswerMode, type AssistantChart, type AssistantResult, type AssistantStatus } from "../../lib/assistantApi";
import { MAX_MESSAGES, ask, resetConversation, stopGeneration, useConversation, type ChatMessage } from "../../lib/assistantConversation";
import "./assistant.css";

// La conversation (liee a l'identite authentifiee) vit dans lib/assistantConversation.ts.
// ------------------------------------------------------------------ rendu du texte (sans HTML injecte)
function inline(text: string): ReactNode[] {
  // gras **x** et italique *x* / _x_ ; tout le reste est du texte (aucun HTML interprete)
  return text.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|_[^_\s][^_]*_)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if ((part.startsWith("*") && part.endsWith("*") && part.length > 2) || (part.startsWith("_") && part.endsWith("_") && part.length > 2))
      return <em key={i}>{part.slice(1, -1)}</em>;
    return <span key={i}>{part}</span>;
  });
}

const isTableLine = (line: string) => /^\|.*\|$/.test(line);
const tableCells = (line: string) => line.slice(1, -1).split("|").map((c) => c.trim());

function RichText({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let table: string[] = [];
  const flushList = () => {
    if (list?.items.length) {
      const items = list.items.map((item, i) => <li key={i}>{inline(item)}</li>);
      blocks.push(list.ordered ? <ol key={`o${blocks.length}`}>{items}</ol> : <ul key={`l${blocks.length}`}>{items}</ul>);
    }
    list = null;
  };
  const flushTable = () => {
    // tableau Markdown redige par le modele : ligne de separation ignoree, cellules en texte simple
    const rows = table.filter((l) => !/^\|[\s:|-]+\|$/.test(l)).map(tableCells);
    if (rows.length) {
      const [head, ...body] = rows;
      blocks.push(
        <div key={`t${blocks.length}`} className="chat-table-scroll">
          <table className="chat-table">
            <thead><tr>{head.map((c, j) => <th key={j}>{inline(c)}</th>)}</tr></thead>
            <tbody>{body.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{inline(c)}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      );
    }
    table = [];
  };
  text.split("\n").forEach((raw) => {
    const line = raw.trim();
    if (isTableLine(line)) {
      flushList();
      table.push(line);
      return;
    }
    flushTable();
    const bullet = /^[-•*]\s+/.test(line);
    const numbered = /^\d+[.)]\s+/.test(line);
    if (bullet || numbered) {
      if (!list || list.ordered !== numbered) {
        flushList();
        list = { ordered: numbered, items: [] };
      }
      list.items.push(line.replace(/^([-•*]|\d+[.)])\s+/, ""));
      return;
    }
    flushList();
    if (!line) return;
    if (/^_.*_$/.test(line)) blocks.push(<p key={`n${blocks.length}`} className="chat-note">{line.slice(1, -1)}</p>);
    else if (/^#+\s+/.test(line)) blocks.push(<p key={`h${blocks.length}`} className="chat-heading">{inline(line.replace(/^#+\s*/, ""))}</p>);
    else blocks.push(<p key={`p${blocks.length}`}>{inline(line)}</p>);
  });
  flushList();
  flushTable();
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
          {hasValues && result.chart.categories.length === 1 && (
            <p className="chat-note">Un seul point disponible : aucune évolution n'est mesurable sur ce graphique.</p>
          )}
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
        <button type="button" className={compact ? "icon-button" : "btn btn-ghost btn-sm chat-new"} onClick={resetConversation}
                disabled={!conversation.length} aria-label="Nouvelle conversation" title="Nouvelle conversation">
          <RotateCcw size={16} />{!compact && <span>Nouvelle conversation</span>}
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
          <button type="button" className="chat-stop" onClick={stopGeneration} aria-label="Arrêter la génération" title="Arrêter">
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
