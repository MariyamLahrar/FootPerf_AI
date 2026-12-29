import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, CalendarRange, ClipboardCheck, Dumbbell, Gauge, HeartPulse, List, Lock, MapPin, Route, Timer, Zap } from "lucide-react";
import { cartesian, shortDay } from "../../components/player/charts";
import { localDay, MonthCalendar, PlayerQuery, RulesNote, SectionCard, show, type CalendarMark } from "../../components/player/PlayerUI";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, TextArea } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { Tabs } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { apiErrorMessage } from "../../lib/api";
import { attendanceLabels, formatDateTime, intensityLabels, trainingStatusLabels, trainingTypeLabels } from "../../lib/format";
import { acwrZoneLabels, playerApi, type PlayerTrainings, type TrainingItem } from "../../lib/playerApi";

/** Echelle de Borg CR-10 (perception de l'effort). */
const RPE_LABELS: Record<number, string> = {
  1: "Très très facile",
  2: "Facile",
  3: "Modéré",
  4: "Un peu difficile",
  5: "Difficile",
  6: "Difficile +",
  7: "Très difficile",
  8: "Très difficile +",
  9: "Quasi maximal",
  10: "Maximal",
};

const attendanceTones: Record<string, BadgeTone> = { present: "green", late: "amber", absent: "red", excused: "slate" };
type Scope = "upcoming" | "history";

export function PlayerTrainingsPage() {
  const query = useQuery({ queryKey: ["player", "trainings"], queryFn: () => playerApi.trainings() });
  return (
    <div className="module-page player-page">
      <PageHeader eyebrow="PERFORMANCES SPORTIVES" title="Mes entraînements" description="Séances programmées, données physiques mesurées et charge d’entraînement." />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && <TrainingsContent data={query.data} />}
      </PlayerQuery>
    </div>
  );
}

function TrainingsContent({ data }: { data: PlayerTrainings }) {
  const now = Date.now();
  const upcoming = data.items.filter((i) => new Date(i.starts_at).getTime() >= now && i.status !== "cancelled");
  const history = data.items.filter((i) => !upcoming.includes(i)).reverse();
  // Onglet initial : l'historique s'il reste un RPE a saisir ou si rien n'est programme.
  const [scope, setScope] = useState<Scope>(data.summary.pending_rpe > 0 || (upcoming.length === 0 && history.length > 0) ? "history" : "upcoming");
  const [view, setView] = useState<"list" | "calendar">("list");
  const [reporting, setReporting] = useState<TrainingItem | null>(null);
  const s = data.summary;
  const physical = data.items.filter((i) => i.attendance && i.attendance.distance_km !== null);
  // seances dont le RPE peut encore etre saisi (meme regle que le serveur), la plus ancienne d'abord :
  // c'est elle dont la fenetre de saisie de 7 jours se ferme en premier
  const pending = history.filter((i) => i.can_report_rpe && !i.self_report).reverse();
  const openPending = () => {
    setScope("history");
    setView("list");
    if (pending[0]) {
      setReporting(pending[0]);
      window.setTimeout(() => document.getElementById(`session-${pending[0].id}`)?.scrollIntoView({ block: "center", behavior: "smooth" }), 50);
    }
  };

  const marks = useMemo(() => {
    const result: Record<string, CalendarMark[]> = {};
    for (const i of data.items) {
      const tone: CalendarMark["tone"] = i.status === "cancelled" ? "slate" : i.status === "planned" ? "blue" : i.attendance?.status === "absent" ? "red" : "green";
      (result[localDay(i.starts_at)] ??= []).push({ tone, label: `${trainingTypeLabels[i.type]} · ${trainingStatusLabels[i.status]}` });
    }
    return result;
  }, [data.items]);

  return (
    <>
      {s.pending_rpe > 0 && (
        <div className="player-banner">
          <ClipboardCheck size={18} />
          <span><strong>{s.pending_rpe} séance(s) en attente de votre RPE.</strong> Indiquez l’effort ressenti pour calculer votre charge.</span>
          <button type="button" className="btn btn-primary btn-sm" onClick={openPending} disabled={!pending.length}>Renseigner</button>
        </div>
      )}
      <div className="kpi-grid">
        <KpiCard label="Séances à venir" value={s.upcoming} icon={CalendarRange} tone="blue" />
        <KpiCard label="Séances réalisées" value={s.completed} icon={Dumbbell} tone="green" footnote={`Présence ${show(s.attendance_rate, " %")}`} />
        <KpiCard label="Distance moyenne" value={show(s.avg_distance_km, " km")} icon={Route} tone="violet" footnote={`Vitesse max ${show(s.top_speed_kmh, " km/h")}`} />
        <KpiCard
          label="Charge aiguë / chronique"
          value={`${show(s.acute_load, "", 0)} / ${show(s.chronic_load, "", 0)}`}
          icon={Gauge}
          tone={s.acwr_zone === "high" ? "red" : s.acwr_zone === "watch" ? "amber" : "green"}
          footnote={s.acwr !== null && s.acwr_zone ? `ACWR ${show(s.acwr, "", 2)} · ${acwrZoneLabels[s.acwr_zone]}` : "ACWR : au moins 3 séances chargées requises"}
        />
      </div>

      <div className="chart-grid">
        <SectionCard title="Charge hebdomadaire" icon={<Gauge size={16} />} subtitle={`Monotonie ${show(s.monotony, "", 2)} · contrainte ${show(s.strain, " UA", 0)} (7 jours)`} className="chart-card">
          {data.weekly_load.some((w) => w.load > 0) ? (
            <Chart height={250} option={cartesian(data.weekly_load.map((w) => `Sem. ${shortDay(w.week)}`), [
              { name: "Charge sRPE (UA)", data: data.weekly_load.map((w) => w.load), type: "bar" },
              { name: "Séances", data: data.weekly_load.map((w) => w.sessions), yAxisIndex: 1, color: "#0F172A" },
            ], { secondAxis: true })} />
          ) : <EmptyState compact title="Aucune charge" description="Aucune séance avec RPE sur les 8 dernières semaines." />}
        </SectionCard>
        <SectionCard title="Données physiques par séance" icon={<Activity size={16} />} subtitle="Distance (km) et sprints mesurés (GPS)" className="chart-card">
          {physical.length ? (
            <Chart height={250} option={cartesian(physical.map((i) => shortDay(i.starts_at)), [
              { name: "Distance (km)", data: physical.map((i) => i.attendance?.distance_km ?? null), type: "bar", color: "#3B82F6" },
              { name: "Sprints", data: physical.map((i) => i.attendance?.sprints ?? null), yAxisIndex: 1, color: "#10B981" },
            ], { secondAxis: true })} />
          ) : <EmptyState compact title="Aucune donnée GPS" description="Les données physiques sont saisies par le staff." />}
        </SectionCard>
      </div>

      <section className="panel-card table-card">
        <div className="filter-bar">
          <Tabs<Scope> value={scope} onChange={setScope} tabs={[{ value: "upcoming", label: "À venir", count: upcoming.length }, { value: "history", label: "Historique", count: history.length }]} />
          <div className="view-toggle">
            <button type="button" className={view === "list" ? "active" : ""} aria-label="Vue liste" aria-pressed={view === "list"} onClick={() => setView("list")}><List size={16} /></button>
            <button type="button" className={view === "calendar" ? "active" : ""} aria-label="Vue calendrier" aria-pressed={view === "calendar"} onClick={() => setView("calendar")}><CalendarRange size={16} /></button>
          </div>
        </div>
        {view === "calendar" ? (
          <div className="calendar-wrap">
            <MonthCalendar marks={marks} />
            <p className="muted-note"><i className="legend-dot dot-green" /> Réalisée <i className="legend-dot dot-red" /> Absent <i className="legend-dot dot-blue" /> Programmée <i className="legend-dot dot-slate" /> Annulée</p>
          </div>
        ) : (scope === "upcoming" ? upcoming : history).length === 0 ? (
          <EmptyState title="Aucune séance" description={scope === "upcoming" ? "Aucune séance programmée." : "Aucune séance passée."} />
        ) : (
          <ul className="session-list">
            {(scope === "upcoming" ? upcoming : history).map((item) => <SessionCard key={item.id} item={item} onReport={() => setReporting(item)} />)}
          </ul>
        )}
        <RulesNote rules={data.rules} />
      </section>
      {reporting && <RpeModal item={reporting} onClose={() => setReporting(null)} />}
    </>
  );
}

function SessionCard({ item, onReport }: { item: TrainingItem; onReport: () => void }) {
  const a = item.attendance;
  return (
    <li id={`session-${item.id}`} className={`session-card type-${item.type}`}>
      <div className="session-head">
        <div>
          <strong>{trainingTypeLabels[item.type]}</strong>
          <small>{formatDateTime(item.starts_at)} · {item.duration_min} min{item.location ? <> · <MapPin size={11} /> {item.location}</> : null}</small>
        </div>
        <div className="session-badges">
          <Badge tone={item.intensity === "high" ? "red" : item.intensity === "medium" ? "amber" : "green"}>Intensité {intensityLabels[item.intensity].toLowerCase()}</Badge>
          <Badge tone={item.status === "completed" ? "green" : item.status === "cancelled" ? "slate" : "blue"} dot>{trainingStatusLabels[item.status]}</Badge>
          {a && <Badge tone={attendanceTones[a.status]}>{attendanceLabels[a.status]}</Badge>}
        </div>
      </div>
      {item.objective && <p className="session-objective"><strong>Objectif :</strong> {item.objective}</p>}
      {item.program && (
        <details className="session-program">
          <summary>Programme de la séance</summary>
          <ul>{item.program.split("\n").filter(Boolean).map((line, i) => <li key={i}>{line}</li>)}</ul>
        </details>
      )}
      {a && (a.distance_km !== null || a.avg_heart_rate !== null) && (
        <div className="session-metrics">
          <span><Route size={13} /> {show(a.distance_km, " km")}</span>
          <span><Zap size={13} /> {show(a.max_speed_kmh, " km/h")}</span>
          <span><Activity size={13} /> {show(a.sprints)} sprints · {show(a.accelerations)} accél.</span>
          <span><HeartPulse size={13} /> FC moy. {show(a.avg_heart_rate, " bpm", 0)} · max {show(a.max_heart_rate, " bpm", 0)}</span>
          <span><Timer size={13} /> {show(a.minutes, " min", 0)}</span>
        </div>
      )}
      <div className="session-foot">
        <span className="session-load">
          {item.load !== null ? (
            <>Charge <strong>{item.load} UA</strong> <small>({item.load_source === "official" ? `RPE staff ${a?.rpe ?? "—"}` : `votre RPE ${item.self_report?.rpe ?? "—"}`})</small></>
          ) : <small>Charge non calculée</small>}
          {item.self_report && <Badge tone="violet">Mon RPE : {item.self_report.rpe}/10</Badge>}
        </span>
        {item.can_report_rpe ? (
          <button type="button" className="btn btn-primary btn-sm" onClick={onReport}>{item.self_report ? "Modifier mon RPE" : "Saisir mon RPE"}</button>
        ) : item.rpe_locked_reason && item.status !== "cancelled" ? (
          <small className="locked-hint"><Lock size={11} /> {item.rpe_locked_reason}</small>
        ) : null}
      </div>
    </li>
  );
}

function RpeModal({ item, onClose }: { item: TrainingItem; onClose: () => void }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [rpe, setRpe] = useState(item.self_report?.rpe ?? 5);
  const [comment, setComment] = useState(item.self_report?.comment ?? "");
  const minutes = item.attendance?.minutes ?? item.duration_min;
  const mutation = useMutation({
    mutationFn: () => playerApi.reportRpe(item.id, { rpe, comment: comment.trim() || null }),
    onSuccess: () => {
      // charge, ACWR, tableau de bord, notifications et recommandations (regles et modules IA) recalcules
      void queryClient.invalidateQueries({ queryKey: ["player"] });
      void queryClient.invalidateQueries({ queryKey: ["ai"] });
      toast.success("RPE enregistré. Votre charge a été mise à jour.");
      onClose();
    },
  });
  return (
    <Modal
      open
      title="Effort ressenti (RPE)"
      description={`${trainingTypeLabels[item.type]} · ${formatDateTime(item.starts_at)}`}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="button" className="btn btn-primary" disabled={mutation.isPending} onClick={() => mutation.mutate()}>
            {mutation.isPending && <span className="button-spinner" />} Enregistrer mon RPE
          </button>
        </>
      }
    >
      <div className="stack-form">
        <div className="rpe-picker" role="radiogroup" aria-label="RPE de 1 à 10">
          {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => (
            <button key={n} type="button" role="radio" aria-checked={rpe === n} className={`rpe-button rpe-${n}${rpe === n ? " is-selected" : ""}`} onClick={() => setRpe(n)}>{n}</button>
          ))}
        </div>
        <p className="rpe-caption"><strong>{rpe}/10</strong> — {RPE_LABELS[rpe]}</p>
        <div className="srpe-preview">
          <Gauge size={16} /> sRPE estimée : <strong>{rpe} × {minutes} min = {rpe * minutes} UA</strong>
          <small>Si le staff saisit un RPE officiel, c’est lui qui sera utilisé pour la charge.</small>
        </div>
        <Field label="Commentaire (facultatif)" hint="300 caractères maximum">
          <TextArea maxLength={300} value={comment} onChange={(e) => setComment(e.target.value)} />
        </Field>
        <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      </div>
    </Modal>
  );
}
