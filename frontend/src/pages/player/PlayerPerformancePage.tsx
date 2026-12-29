import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Award, History, Medal, Radar, Ruler, Sparkles, Target, TrendingUp, Trophy } from "lucide-react";
import { dimensionStatusLabel, IpgHistoryChart, IpgSummary, PositionComparison, UnscoredDimensionsNote } from "../../components/ipg/Ipg";
import { cartesian, radar, radarReady, shortDay } from "../../components/player/charts";
import { PlayerQuery, ProgressBar, RulesNote, scoreTone, SectionCard, show, TrendBadge } from "../../components/player/PlayerUI";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { PageHeader } from "../../components/ui/PageHeader";
import { Tabs } from "../../components/ui/Tabs";
import { formatDate } from "../../lib/format";
import { playerApi, type Dimension, type Performance } from "../../lib/playerApi";

type Period = "30" | "45" | "90";
/** Indicateurs pour lesquels une baisse est une bonne nouvelle. */
const LOWER_IS_BETTER = new Set(["fatigue", "stress", "unavailable_days", "cards", "fouls_per90", "monotony"]);
/** Indicateurs de charge : une variation n'est ni bonne ni mauvaise en soi. */
const NEUTRAL = new Set(["acute_load", "acwr", "weekly_load", "avg_heart_rate"]);

export function PlayerPerformancePage() {
  const [period, setPeriod] = useState<Period>("45");
  const query = useQuery({ queryKey: ["player", "performance", period], queryFn: () => playerApi.performance(Number(period)), placeholderData: keepPreviousData });
  return (
    <div className="module-page player-page">
      <PageHeader
        eyebrow="PERFORMANCES SPORTIVES"
        title="Mes performances"
        description="Les 7 dimensions du suivi et l’indice de performance global (IPG), période récente comparée à la précédente. Scores calculés par règles explicites, sans IA."
        actions={<Tabs<Period> value={period} onChange={setPeriod} tabs={[{ value: "30", label: "30 j" }, { value: "45", label: "45 j" }, { value: "90", label: "90 j" }]} />}
      />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && <PerformanceContent data={query.data} />}
      </PlayerQuery>
    </div>
  );
}

function PerformanceContent({ data }: { data: Performance }) {
  const [recentStart, recentEnd] = data.periods.recent;
  const [prevStart, prevEnd] = data.periods.previous;
  return (
    <>
      <p className="period-caption">
        Période récente : <strong>{formatDate(recentStart)} → {formatDate(recentEnd)}</strong> · période précédente : {formatDate(prevStart)} → {formatDate(prevEnd)}
      </p>
      <div className="perf-top">
        <SectionCard title="Profil de performance" icon={<Radar size={16} />} subtitle="Dimensions notées sur 100" className="chart-card">
          {radarReady(data.dimensions) ? <Chart height={320} option={radar(data.dimensions)} /> : <EmptyState compact title="Données insuffisantes" description="Au moins trois dimensions notées sont nécessaires." />}
          <UnscoredDimensionsNote dimensions={data.dimensions} />
        </SectionCard>
        <div className="perf-side">
          <SectionCard title="Points forts" icon={<Award size={16} />}>
            {data.strengths.length ? (
              <ul className="tag-list">{data.strengths.map((s) => <li key={s.dimension} className="tag-good"><strong>{s.dimension}</strong> {show(s.score, "/100")}<small>{s.rule}</small></li>)}</ul>
            ) : <p className="muted-note">Aucune dimension au-dessus de 75/100 sur la période.</p>}
          </SectionCard>
          <SectionCard title="Axes d’amélioration" icon={<Target size={16} />}>
            {data.improvements.length ? (
              <ul className="tag-list">{data.improvements.map((s) => <li key={s.dimension} className="tag-bad"><strong>{s.dimension}</strong> {show(s.score, "/100")}<small>{s.rule}</small></li>)}</ul>
            ) : <p className="muted-note">Aucune dimension sous 50/100 sur la période.</p>}
          </SectionCard>
          <SectionCard title="Indice de performance global" icon={<Sparkles size={16} />} subtitle="Score sur 100, couverture et confiance">
            <IpgSummary ipg={data.ipg} />
          </SectionCard>
        </div>
      </div>

      <div className="dimension-grid">
        {data.dimensions.map((d) => <DimensionCard key={d.key} dimension={d} />)}
      </div>

      <div className="chart-grid">
        <SectionCard title="Évolution de l’IPG" icon={<History size={16} />} subtitle={`Fenêtres glissantes de ${data.ipg.history_window_days} jours`} className="chart-card">
          <IpgHistoryChart ipg={data.ipg} />
        </SectionCard>
        <SectionCard title="Comparaison avec votre poste" icon={<Ruler size={16} />} subtitle="Centiles de vos KPI (50 = médiane du référentiel)" className="chart-card">
          <PositionComparison dimensions={data.dimensions} roleLabel={data.ipg.role_label} />
        </SectionCard>
      </div>

      <div className="chart-grid">
        <SectionCard title="Évolution match par match" icon={<TrendingUp size={16} />} subtitle="Passes et duels réussis (%), xG" className="chart-card">
          {data.match_series.length ? (
            <Chart height={250} option={cartesian(data.match_series.map((m) => shortDay(m.date)), [
              { name: "Passes (%)", data: data.match_series.map((m) => m.pass_accuracy), area: true },
              { name: "Duels (%)", data: data.match_series.map((m) => m.duel_success) },
              { name: "xG", data: data.match_series.map((m) => m.xg), yAxisIndex: 1, color: "#8B5CF6", type: "bar" },
            ], { secondAxis: true, yMax: 100 })} />
          ) : <EmptyState compact title="Aucun match" description="Aucun match joué sur les deux périodes." />}
        </SectionCard>
        <SectionCard title="Charge et bien-être hebdomadaires" icon={<TrendingUp size={16} />} subtitle="Charge sRPE (UA) et score moyen de bien-être" className="chart-card">
          {data.weekly_series.some((w) => w.load > 0 || w.wellness) ? (
            <Chart height={250} option={cartesian(data.weekly_series.map((w) => shortDay(w.week)), [
              { name: "Charge (UA)", data: data.weekly_series.map((w) => w.load), type: "bar", color: "#CBD5E1" },
              { name: "Bien-être (/25)", data: data.weekly_series.map((w) => w.wellness ?? null), yAxisIndex: 1, color: "#10B981" },
            ], { secondAxis: true })} />
          ) : <EmptyState compact title="Aucune donnée" description="Aucune charge ni questionnaire sur la période." />}
        </SectionCard>
      </div>

      <div className="chart-grid">
        <SectionCard title="Records personnels" icon={<Trophy size={16} />} subtitle="Meilleures valeurs sur l’ensemble de vos matchs">
          {data.best.length ? (
            <ul className="best-list">
              {data.best.map((b) => (
                <li key={b.label}><Medal size={18} /><div><strong>{b.value}</strong><span>{b.label}</span><small>{b.context} · {formatDate(b.date)}</small></div></li>
              ))}
            </ul>
          ) : <p className="muted-note">Aucun record disponible.</p>}
        </SectionCard>
        <SectionCard title="Tendances marquantes" icon={<TrendingUp size={16} />} subtitle="Variations de plus de 10 % entre les deux périodes">
          {data.trends.length ? (
            <div className="table-scroll">
            <table className="data-table compact-table">
              <thead><tr><th>Indicateur</th><th className="number-cell">Récent</th><th className="number-cell">Précédent</th><th>Tendance</th></tr></thead>
              <tbody>
                {data.trends.map((t) => (
                  <tr key={`${t.dimension}-${t.indicator}`}>
                    <td>{t.indicator}<small className="cell-sub">{t.dimension}</small></td>
                    <td className="number-cell"><strong>{show(t.value, t.unit ? ` ${t.unit}` : "")}</strong></td>
                    <td className="number-cell">{show(t.previous, t.unit ? ` ${t.unit}` : "")}</td>
                    <td><TrendBadge trend={t.trend} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          ) : <p className="muted-note">Aucune variation significative.</p>}
        </SectionCard>
      </div>
      <RulesNote rules={data.rules} />
    </>
  );
}

function DimensionCard({ dimension: d }: { dimension: Dimension }) {
  const tone = scoreTone(d.score);
  return (
    <article className={`panel-card dimension-card${d.available ? "" : " is-unavailable"}`}>
      <header>
        <h3>{d.label}</h3>
        {d.score !== null ? <strong className={`dimension-score tone-${tone}`}>{show(d.score, "", 0)}<small>/100</small></strong> : <span className={`dimension-status${d.status === "restricted" ? " is-restricted" : ""}`}>{dimensionStatusLabel(d)}</span>}
      </header>
      {d.score !== null && <ProgressBar value={d.score} tone={tone} label={`Score ${d.label}`} />}
      {d.score !== null && d.previous_score !== null && <small className="dimension-prev">Période précédente : {show(d.previous_score, "/100", 0)}</small>}
      {d.kpis.some((k) => k.score !== null) && (
        <ul className="kpi-score-list" aria-label={`KPI notés : ${d.label}`}>
          {d.kpis.filter((k) => k.score !== null).map((k) => (
            <li key={k.key}><span>{k.label}{k.experimental && <em title="Seuil ou référentiel expérimental"> · exp.</em>}</span><strong>{show(k.score, "/100", 0)}</strong><small>{k.rule}</small></li>
          ))}
        </ul>
      )}
      {!d.available ? (
        <p className="muted-note">Aucune donnée sur la période.</p>
      ) : (
        <ul className="indicator-list">
          {d.indicators.map((i) => (
            <li key={i.key}>
              <span>{i.label}</span>
              <strong>{show(i.value, i.unit ? ` ${i.unit}` : "")}</strong>
              <TrendBadge trend={i.trend} lowerIsBetter={LOWER_IS_BETTER.has(i.key)} neutral={NEUTRAL.has(i.key)} />
            </li>
          ))}
        </ul>
      )}
      <small className="dimension-rule">{d.score_rule ?? "Pas de score : aucun référentiel validé pour cette dimension, les indicateurs sont affichés tels quels."}</small>
    </article>
  );
}
