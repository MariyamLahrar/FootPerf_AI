import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowDownRight, ArrowRight, ArrowUpRight, BatteryCharging, Gauge, Info, Moon, ShieldAlert, ShieldCheck, Stethoscope } from "lucide-react";
import { Link } from "react-router-dom";
import { cartesian, shortDay } from "../../components/player/charts";
import { PlayerQuery, RulesNote, SectionCard, show } from "../../components/player/PlayerUI";
import { Badge } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { PageHeader } from "../../components/ui/PageHeader";
import { Tabs } from "../../components/ui/Tabs";
import { absenceLabels, formatDate, formatWeekday } from "../../lib/format";
import { acwrZoneLabels, acwrZoneTones, playerApi, zoneLabels, zoneTones, type Recovery } from "../../lib/playerApi";
import type { AbsenceType } from "../../types";

const TREND_ITEMS: { key: string; label: string; unit: string }[] = [
  { key: "score", label: "Score de bien-être", unit: "/25" },
  { key: "sleep_hours", label: "Sommeil", unit: " h" },
  { key: "sleep_quality", label: "Qualité du sommeil", unit: "/5" },
  { key: "fatigue", label: "Fatigue", unit: "/5" },
  { key: "soreness", label: "Douleurs", unit: "/5" },
  { key: "stress", label: "Stress", unit: "/5" },
];

export function RecoveryPage() {
  const query = useQuery({ queryKey: ["player", "recovery"], queryFn: playerApi.recovery });
  return (
    <div className="module-page player-page">
      <PageHeader eyebrow="SANTÉ ET BIEN-ÊTRE" title="Ma récupération" description="Sommeil, fatigue, douleurs et charge récente : un suivi descriptif de votre état de forme." />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && <RecoveryContent data={query.data} />}
      </PlayerQuery>
    </div>
  );
}

function RecoveryContent({ data }: { data: Recovery }) {
  const [range, setRange] = useState<"7" | "30">("7");
  const series = range === "7" ? data.series.slice(-7) : data.series;
  const labels = series.map((d) => shortDay(d.date));
  const hasWellness = series.some((d) => d.score !== null);
  const absence = data.availability.absence;

  return (
    <>
      <div className="player-banner banner-info"><Info size={17} /> <span>{data.disclaimer}</span></div>

      <div className="recovery-top">
        <section className={`panel-card availability-card ${data.availability.status === "available" ? "is-ok" : "is-out"}`}>
          {data.availability.status === "available" ? <ShieldCheck size={26} /> : <ShieldAlert size={26} />}
          <div>
            <span className="field-label">Disponibilité officielle</span>
            <strong>{data.availability.status === "available" ? "Disponible" : "Indisponible"}</strong>
            {absence && <small>{absenceLabels[absence.type as AbsenceType] ?? absence.type} · depuis le {formatDate(absence.start_date)}{absence.end_date ? ` jusqu’au ${formatDate(absence.end_date)}` : ""}</small>}
          </div>
        </section>
        <section className="panel-card availability-card">
          <Moon size={26} />
          <div>
            <span className="field-label">Dernière réponse</span>
            {data.latest ? (
              <>
                <strong>{data.latest.score}/25 <Badge tone={zoneTones[data.latest.zone]}>{zoneLabels[data.latest.zone]}</Badge></strong>
                <small>{formatWeekday(data.latest.entry_date)} · sommeil {show(data.latest.sleep_hours, " h", 2)} · fatigue {data.latest.fatigue}/5 · douleurs {data.latest.soreness}/5</small>
              </>
            ) : <small>Aucun questionnaire. <Link to="/player/bien-etre">Répondre</Link></small>}
          </div>
        </section>
        <section className="panel-card availability-card">
          <Gauge size={26} />
          <div>
            <span className="field-label">Charge récente</span>
            <strong>{show(data.load.acute_load, " UA", 0)} {data.load.acwr_zone && <Badge tone={acwrZoneTones[data.load.acwr_zone]}>{acwrZoneLabels[data.load.acwr_zone]}</Badge>}</strong>
            <small>ACWR {show(data.load.acwr, "", 2)} · chronique {show(data.load.chronic_load, " UA", 0)} · {data.load.sessions_28d} séance(s) sur 28 j</small>
          </div>
        </section>
      </div>

      {data.messages.length > 0 && (
        <SectionCard title="Points d’attention" icon={<Stethoscope size={16} />} subtitle="Messages informatifs issus de règles documentées : en cas de doute, contactez le staff médical.">
          <ul className="rule-messages">
            {data.messages.map((m) => (
              <li key={m.title} className={`rule-message level-${m.level}`}>
                {m.level === "attention" ? <AlertTriangle size={17} /> : <Info size={17} />}
                <div><strong>{m.title}</strong><p>{m.message}</p><small>Règle : {m.rule}</small></div>
              </li>
            ))}
          </ul>
        </SectionCard>
      )}

      <div className="trend-grid">
        {TREND_ITEMS.map(({ key, label, unit }) => {
          const t = data.trends[key];
          const Icon = t?.trend === "up" ? ArrowUpRight : t?.trend === "down" ? ArrowDownRight : ArrowRight;
          return (
            <article key={key} className={`trend-card meaning-${t?.meaning ?? "none"}`}>
              <span>{label}</span>
              <strong>{show(t?.recent ?? null, unit)}</strong>
              <small>
                {t?.previous !== null && t?.previous !== undefined ? <><Icon size={12} /> vs {show(t.previous, unit)} (7 j précédents)</> : "Pas de comparaison possible"}
              </small>
            </article>
          );
        })}
      </div>

      <SectionCard
        title="Évolution de la récupération"
        icon={<BatteryCharging size={16} />}
        subtitle="Score de bien-être et charge quotidienne (UA)"
        actions={<Tabs<"7" | "30"> value={range} onChange={setRange} tabs={[{ value: "7", label: "7 jours" }, { value: "30", label: "30 jours" }]} />}
        className="chart-card"
      >
        {hasWellness || series.some((d) => d.load) ? (
          <Chart height={280} option={cartesian(labels, [
            { name: "Charge (UA)", data: series.map((d) => d.load), type: "bar", color: "#CBD5E1", yAxisIndex: 1 },
            { name: "Score bien-être", data: series.map((d) => d.score), color: "#10B981", area: true },
          ], { secondAxis: true, yMin: 5, yMax: 25 })} />
        ) : <EmptyState compact title="Aucune donnée" description="Aucun questionnaire ni séance sur cette période." />}
      </SectionCard>

      <div className="chart-grid">
        <SectionCard title="Sommeil" icon={<Moon size={16} />} subtitle="Durée (h) et qualité (1-5)" className="chart-card">
          {hasWellness ? (
            <Chart height={240} option={cartesian(labels, [
              { name: "Heures", data: series.map((d) => d.sleep_hours), type: "bar", color: "#3B82F6" },
              { name: "Qualité", data: series.map((d) => d.sleep_quality), yAxisIndex: 1, color: "#0F172A" },
            ], { secondAxis: true })} />
          ) : <EmptyState compact title="Aucune donnée" description="Complétez votre questionnaire." />}
        </SectionCard>
        <SectionCard title="Fatigue, douleurs et stress" icon={<AlertTriangle size={16} />} subtitle="Échelles 1 (faible) à 5 (élevé)" className="chart-card">
          {hasWellness ? (
            <Chart height={240} option={cartesian(labels, [
              { name: "Fatigue", data: series.map((d) => d.fatigue), color: "#F59E0B" },
              { name: "Douleurs", data: series.map((d) => d.soreness), color: "#EF4444" },
              { name: "Stress", data: series.map((d) => d.stress), color: "#8B5CF6" },
            ], { yMin: 1, yMax: 5 })} />
          ) : <EmptyState compact title="Aucune donnée" description="Complétez votre questionnaire." />}
        </SectionCard>
      </div>
      <RulesNote rules={data.rules} />
    </>
  );
}
