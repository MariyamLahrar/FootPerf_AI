import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Activity, BatteryLow, Footprints, Gauge, HeartPulse, Lock, MessageSquareText, Moon, Timer, TriangleAlert, Users, Zap } from "lucide-react";
import { cartesian, shortDay } from "../../components/player/charts";
import { RulesNote, SectionCard } from "../../components/player/PlayerUI";
import { dash, Disclaimer, ExportButtons, PlayerLink, positionText, StaffAvailabilityBadge, StaffGate, TeamSelect } from "../../components/staff/StaffUI";
import { Badge } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { formatDate, todayIso } from "../../lib/format";
import { acwrZoneLabels, acwrZoneTones, zoneLabels, zoneTones } from "../../lib/playerApi";
import { recoveryStatusLabels, recoveryStatusTones, reportPath, staffApi, useStaffContext, type WellnessAvg } from "../../lib/staffApi";

const DESCRIPTIVE = "Indicateurs descriptifs calculés à partir des données saisies : ils aident au suivi et ne constituent pas un diagnostic.";

function heatClass(value: number | null, max: number): string {
  if (value === null || value === 0) return "heat-0";
  const ratio = value / Math.max(max, 1);
  if (ratio < 0.25) return "heat-1";
  if (ratio < 0.5) return "heat-2";
  if (ratio < 0.75) return "heat-3";
  return "heat-4";
}

// ------------------------------------------------------------------ charge physique
export function StaffLoadPage() {
  return (
    <StaffGate module="load">
      <LoadContent />
    </StaffGate>
  );
}

function LoadContent() {
  const { can } = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const [days, setDays] = useState("28");
  const query = useQuery({ queryKey: ["staff", "load", teamId, days], queryFn: () => staffApi.load({ team_id: teamId, days }), placeholderData: keepPreviousData });
  const data = query.data;
  const heatMax = useMemo(() => Math.max(0, ...(data?.heatmap.rows.flatMap((r) => r.values.map((v) => v ?? 0)) ?? [0])), [data]);
  return (
    <div className="module-page">
      <PageHeader
        eyebrow="SUIVI PHYSIQUE"
        title="Charge physique"
        description="sRPE, ACWR, distance, vitesse, sprints, accélérations et fréquence cardiaque issus des séances enregistrées."
        actions={
          <>
            <TeamSelect value={teamId} onChange={setTeamId} />
            <SelectInput aria-label="Période" value={days} options={[{ value: "7", label: "7 jours" }, { value: "14", label: "14 jours" }, { value: "28", label: "28 jours" }, { value: "56", label: "56 jours" }]} onChange={(e) => setDays(e.target.value)} />
            {can("view_reports") && <ExportButtons path={reportPath.load()} params={{ team_id: teamId || undefined, days }} />}
          </>
        }
      />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul de la charge">
        {data && (
          <div className="staff-stack">
            <div className="kpi-grid kpi-grid-5">
              <KpiCard label="Séances (période)" value={data.summary.sessions} icon={Timer} tone="slate" />
              <KpiCard label="ACWR moyen" value={dash(data.summary.avg_acwr, "", 2)} icon={Gauge} tone="green" footnote="Zone optimale 0,8 – 1,3" />
              <KpiCard label="Charge hebdo moyenne" value={dash(data.summary.avg_week_load)} icon={Activity} tone="blue" footnote="sRPE (UA)" />
              <KpiCard label="Distance totale" value={dash(data.summary.total_distance_km, " km")} icon={Footprints} tone="violet" />
              <KpiCard label="Sprints (total)" value={dash(data.summary.total_sprints)} icon={Zap} tone="amber" />
            </div>
            <div className="stat-strip">
              <div><small>ACWR &lt; 0,8 (sous-charge)</small><strong>{data.zones.low}</strong></div>
              <div><small>Zone optimale</small><strong>{data.zones.optimal}</strong></div>
              <div><small>À surveiller (1,3–1,5)</small><strong>{data.zones.watch}</strong></div>
              <div><small>Élevé (&gt; 1,5)</small><strong>{data.zones.high}</strong></div>
              <div><small>Historique insuffisant</small><strong>{data.zones.insufficient}</strong></div>
            </div>
            <div className="staff-two-even">
              <SectionCard title="Charge aiguë / chronique" subtitle="Moyennes glissantes 7 j et 28 j (sRPE)" className="staff-section">
                <Chart
                  height={260}
                  option={cartesian(
                    data.daily.map((d) => shortDay(d.date)),
                    [
                      { name: "Aiguë (7 j)", data: data.daily.map((d) => d.acute), area: true },
                      { name: "Chronique (28 j)", data: data.daily.map((d) => d.chronic), color: "#0F172A" },
                      { name: "ACWR", data: data.daily.map((d) => d.acwr), yAxisIndex: 1, color: "#F59E0B" },
                    ],
                    { secondAxis: true },
                  )}
                />
              </SectionCard>
              <SectionCard title="Charge hebdomadaire" subtitle="Somme des sRPE par semaine" className="staff-section">
                <Chart height={260} option={cartesian(data.weekly.map((w) => shortDay(w.week)), [{ name: "Charge (UA)", data: data.weekly.map((w) => w.load || null), type: "bar" }, { name: "Séances", data: data.weekly.map((w) => w.sessions), yAxisIndex: 1, color: "#0F172A" }], { secondAxis: true })} />
              </SectionCard>
            </div>
            <section className="panel-card table-card">
              <div className="panel-heading" style={{ padding: "14px 16px 0" }}><div><h3>Carte de chaleur — charge quotidienne (14 derniers jours)</h3><p>Plus la case est foncée, plus la charge sRPE du jour est élevée.</p></div></div>
              <div className="table-scroll">
                <table className="data-table compact-table">
                  <thead><tr><th className="sticky-name">Joueur</th>{data.heatmap.days.map((d) => <th key={d}>{shortDay(d)}</th>)}</tr></thead>
                  <tbody>
                    {data.heatmap.rows.map((row) => (
                      <tr key={row.player_id}>
                        <td className="sticky-name">{row.name}</td>
                        {row.values.map((v, i) => <td key={i}><span className={`heatmap-cell ${heatClass(v, heatMax)}`}>{v ?? "·"}</span></td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <section className="panel-card table-card">
              <div className="table-scroll">
                <table className="data-table compact-table">
                  <thead><tr><th className="sticky-name">Joueur</th><th>Poste</th><th>Séances</th><th>Charge période</th><th>Aiguë</th><th>Chronique</th><th>ACWR</th><th>Monotonie</th><th>Distance</th><th>Vmax</th><th>Sprints</th><th>Accél.</th><th>FC moy.</th><th>RPE moy.</th></tr></thead>
                  <tbody>
                    {data.players.map((p) => (
                      <tr key={p.player_id}>
                        <td className="sticky-name"><PlayerLink id={p.player_id} name={p.name} sub={p.team_name} /></td>
                        <td>{positionText(p.position)}</td>
                        <td>{p.sessions}</td>
                        <td>{dash(p.period_load)}</td>
                        <td>{dash(p.acute_load)}</td>
                        <td>{dash(p.chronic_load)}</td>
                        <td>{p.acwr_zone ? <Badge tone={acwrZoneTones[p.acwr_zone]}>{dash(p.acwr, "", 2)} · {acwrZoneLabels[p.acwr_zone]}</Badge> : "—"}</td>
                        <td>{dash(p.monotony, "", 2)}</td>
                        <td>{dash(p.distance_km, " km")}</td>
                        <td>{dash(p.max_speed_kmh, " km/h")}</td>
                        <td>{dash(p.sprints)}</td>
                        <td>{dash(p.accelerations)}</td>
                        <td>{dash(p.avg_heart_rate, "", 0)}</td>
                        <td>{dash(p.avg_rpe)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <Disclaimer>{DESCRIPTIVE}</Disclaimer>
            <RulesNote rules={data.rules} />
          </div>
        )}
      </QueryState>
    </div>
  );
}

// ------------------------------------------------------------------ fatigue
export function StaffFatiguePage() {
  return (
    <StaffGate module="fatigue">
      <FatigueContent />
    </StaffGate>
  );
}

function trendOf(recent: number | null | undefined, previous: number | null | undefined) {
  if (recent == null || previous == null) return null;
  const diff = recent - previous;
  if (Math.abs(diff) < 0.3) return { label: "stable", tone: "slate" as const };
  return diff > 0 ? { label: `+${diff.toFixed(1)}`, tone: "red" as const } : { label: diff.toFixed(1), tone: "green" as const };
}

function FatigueContent() {
  const { can } = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const wellness = useQuery({ queryKey: ["staff", "wellness", teamId, ""], queryFn: () => staffApi.wellness({ team_id: teamId }), placeholderData: keepPreviousData });
  const load = useQuery({ queryKey: ["staff", "load", teamId, "28"], queryFn: () => staffApi.load({ team_id: teamId, days: 28 }), enabled: can("view_load") });
  const acwr = new Map((load.data?.players ?? []).map((p) => [p.player_id, p]));
  const data = wellness.data;
  const rows = [...(data?.players ?? [])].sort((a, b) => (b.avg_7d.fatigue ?? -1) - (a.avg_7d.fatigue ?? -1));
  return (
    <div className="module-page">
      <PageHeader eyebrow="SUIVI PHYSIQUE" title="Fatigue" description="Fatigue, courbatures et sommeil déclarés dans les questionnaires des joueurs, croisés avec la charge d’entraînement." actions={<TeamSelect value={teamId} onChange={setTeamId} />} />
      <QueryState isLoading={wellness.isLoading} error={wellness.error} onRetry={() => void wellness.refetch()} label="Chargement">
        {data && (
          <div className="staff-stack">
            <div className="kpi-grid kpi-grid-4">
              <KpiCard label="Fatigue moyenne 7 j" value={dash(data.trend_7d.fatigue, "/5")} icon={BatteryLow} tone="amber" footnote={`7 j précédents : ${dash(data.previous_7d.fatigue, "/5")}`} />
              <KpiCard label="Courbatures 7 j" value={dash(data.trend_7d.soreness, "/5")} icon={Activity} tone="red" footnote={`7 j précédents : ${dash(data.previous_7d.soreness, "/5")}`} />
              <KpiCard label="Sommeil moyen 7 j" value={dash(data.trend_7d.sleep_hours, " h")} icon={Moon} tone="blue" footnote={`30 j : ${dash(data.trend_30d.sleep_hours, " h")}`} />
              <KpiCard label="Participation 7 j" value={dash(data.participation_7d, " %")} icon={Users} tone="green" />
            </div>
            <SectionCard title="Tendance de l’effectif" subtitle="Moyennes quotidiennes des réponses (échelle 1 à 5 ; sommeil en heures)" className="staff-section">
              <Chart
                height={260}
                option={cartesian(
                  data.series.map((p) => shortDay(p.date)),
                  [
                    { name: "Fatigue", data: data.series.map((p) => p.fatigue ?? null), color: "#F59E0B" },
                    { name: "Courbatures", data: data.series.map((p) => p.soreness ?? null), color: "#EF4444" },
                    { name: "Sommeil (h)", data: data.series.map((p) => p.sleep_hours ?? null), yAxisIndex: 1, color: "#3B82F6" },
                  ],
                  { secondAxis: true },
                )}
              />
            </SectionCard>
            <section className="panel-card table-card">
              <div className="table-scroll">
                <table className="data-table compact-table">
                  <thead><tr><th className="sticky-name">Joueur</th><th>Fatigue du jour</th><th>Fatigue 7 j</th><th>Fatigue 30 j</th><th>Écart</th><th>Courbatures 7 j</th><th>Sommeil 7 j</th>{can("view_load") && <th>ACWR</th>}<th>Réponses 7 j</th></tr></thead>
                  <tbody>
                    {rows.map((p) => {
                      const trend = trendOf(p.avg_7d.fatigue, p.avg_30d.fatigue);
                      const load7 = acwr.get(p.player_id);
                      return (
                        <tr key={p.player_id}>
                          <td className="sticky-name"><PlayerLink id={p.player_id} name={p.name} sub={p.team_name} /></td>
                          <td>{p.entry ? `${p.entry.fatigue}/5` : "—"}</td>
                          <td>{dash(p.avg_7d.fatigue)}</td>
                          <td>{dash(p.avg_30d.fatigue)}</td>
                          <td>{trend ? <Badge tone={trend.tone}>{trend.label}</Badge> : "—"}</td>
                          <td>{dash(p.avg_7d.soreness)}</td>
                          <td>{dash(p.avg_7d.sleep_hours, " h")}</td>
                          {can("view_load") && <td>{load7?.acwr_zone ? <Badge tone={acwrZoneTones[load7.acwr_zone]}>{dash(load7.acwr, "", 2)}</Badge> : "—"}</td>}
                          <td>{p.responses_7d}/7</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
            <Disclaimer>{DESCRIPTIVE} Écart = fatigue moyenne 7 j − fatigue moyenne 30 j (rouge : fatigue en hausse).</Disclaimer>
            <RulesNote rules={data.rules} />
          </div>
        )}
      </QueryState>
    </div>
  );
}

// ------------------------------------------------------------------ bien-etre
function avgCompare(label: string, recent: WellnessAvg, previous: WellnessAvg, key: keyof WellnessAvg, suffix: string) {
  return (
    <div>
      <small>{label}</small>
      <strong>{dash(recent[key], suffix)}</strong>
      <small>7 j précédents : {dash(previous[key], suffix)}</small>
    </div>
  );
}

export function StaffWellnessPage() {
  return (
    <StaffGate module="wellness">
      <WellnessContent />
    </StaffGate>
  );
}

function WellnessContent() {
  const [teamId, setTeamId] = useState("");
  const [day, setDay] = useState(todayIso());
  const query = useQuery({ queryKey: ["staff", "wellness", teamId, day], queryFn: () => staffApi.wellness({ team_id: teamId, day }), placeholderData: keepPreviousData });
  const data = query.data;
  return (
    <div className="module-page">
      <PageHeader
        eyebrow="SUIVI PHYSIQUE"
        title="Bien-être"
        description="Questionnaires quotidiens remplis par les joueurs. Le staff consulte les réponses sans pouvoir les modifier."
        actions={
          <>
            <TeamSelect value={teamId} onChange={setTeamId} />
            <input className="input" type="date" aria-label="Jour" max={todayIso()} value={day} onChange={(e) => setDay(e.target.value || todayIso())} />
          </>
        }
      />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement des questionnaires">
        {data && (
          <div className="staff-stack">
            <div className="kpi-grid kpi-grid-4">
              <KpiCard label={`Taux de réponse (${formatDate(data.date)})`} value={dash(data.response_rate, " %")} icon={HeartPulse} tone="green" footnote={`${data.missing.length} questionnaire(s) manquant(s)`} />
              <KpiCard label="Participation 7 j" value={dash(data.participation_7d, " %")} icon={Users} tone="blue" />
              <KpiCard label="Score moyen 7 j" value={dash(data.trend_7d.score, "/25")} icon={Activity} tone="violet" footnote={`30 j : ${dash(data.trend_30d.score, "/25")}`} />
              <KpiCard label="Sommeil moyen 7 j" value={dash(data.trend_7d.sleep_hours, " h")} icon={Moon} tone="slate" />
            </div>
            <div className="stat-strip">
              {avgCompare("Score /25", data.trend_7d, data.previous_7d, "score", "")}
              {avgCompare("Fatigue /5", data.trend_7d, data.previous_7d, "fatigue", "")}
              {avgCompare("Courbatures /5", data.trend_7d, data.previous_7d, "soreness", "")}
              {avgCompare("Stress /5", data.trend_7d, data.previous_7d, "stress", "")}
              {avgCompare("Sommeil", data.trend_7d, data.previous_7d, "sleep_hours", " h")}
            </div>
            <div className="staff-two">
              <SectionCard title="Évolution sur 30 jours" className="staff-section">
                <Chart
                  height={260}
                  option={cartesian(
                    data.series.map((p) => shortDay(p.date)),
                    [
                      { name: "Score moyen /25", data: data.series.map((p) => p.score ?? null), area: true },
                      { name: "Réponses", data: data.series.map((p) => p.responses), type: "bar", yAxisIndex: 1, color: "#CBD5E1" },
                    ],
                    { secondAxis: true },
                  )}
                />
              </SectionCard>
              <SectionCard title="Questionnaires manquants" icon={<TriangleAlert size={15} />} subtitle={formatDate(data.date)} className="staff-section">
                {data.missing.length === 0 ? <EmptyState compact title="Complet" description="Tous les joueurs ont répondu." /> : (
                  <ul className="recent-list">
                    {data.missing.map((m) => (
                      <li key={m.player_id}><div><strong>{m.name}</strong><small>Dernière réponse : {m.last_answer ? formatDate(m.last_answer) : "jamais"}</small></div></li>
                    ))}
                  </ul>
                )}
              </SectionCard>
            </div>
            <section className="panel-card table-card">
              <div className="panel-heading" style={{ padding: "14px 16px 0" }}>
                <div><h3>Réponses du {formatDate(data.date)}</h3><p>{data.comments_visible ? "Commentaires visibles pour votre profil (confidentiels, à ne pas diffuser)." : "Les commentaires libres sont réservés au préparateur physique et au staff médical."}</p></div>
              </div>
              <div className="table-scroll">
                <table className="data-table compact-table">
                  <thead><tr><th className="sticky-name">Joueur</th><th>Score</th><th>Sommeil</th><th>Qualité</th><th>Fatigue</th><th>Courbatures</th><th>Stress</th><th>Humeur</th><th>Motivation</th><th>Moy. 7 j</th><th>Commentaire</th></tr></thead>
                  <tbody>
                    {data.players.map((p) => (
                      <tr key={p.player_id}>
                        <td className="sticky-name"><PlayerLink id={p.player_id} name={p.name} sub={p.team_name} /></td>
                        <td>{p.entry ? <Badge tone={zoneTones[p.entry.zone]}>{p.entry.score}/25 · {zoneLabels[p.entry.zone]}</Badge> : <span className="muted-cell">Pas de réponse</span>}</td>
                        <td>{dash(p.entry?.sleep_hours, " h")}</td>
                        <td>{dash(p.entry?.sleep_quality)}</td>
                        <td>{dash(p.entry?.fatigue)}</td>
                        <td>{dash(p.entry?.soreness)}</td>
                        <td>{dash(p.entry?.stress)}</td>
                        <td>{dash(p.entry?.mood)}</td>
                        <td>{dash(p.entry?.motivation)}</td>
                        <td>{dash(p.avg_7d.score)}</td>
                        <td>{data.comments_visible ? (p.entry?.comment ? <span title={p.entry.comment}><MessageSquareText size={13} /> {p.entry.comment}</span> : "—") : <span className="confidential"><Lock size={12} /> Réservé</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <RulesNote rules={data.rules} />
          </div>
        )}
      </QueryState>
    </div>
  );
}

// ------------------------------------------------------------------ recuperation
export function StaffRecoveryPage() {
  return (
    <StaffGate module="recovery">
      <RecoveryContent />
    </StaffGate>
  );
}

function RecoveryContent() {
  const [teamId, setTeamId] = useState("");
  const [status, setStatus] = useState("");
  const query = useQuery({ queryKey: ["staff", "recovery", teamId], queryFn: () => staffApi.recovery({ team_id: teamId }), placeholderData: keepPreviousData });
  const data = query.data;
  const rows = (data?.players ?? []).filter((p) => !status || p.status === status);
  return (
    <div className="module-page">
      <PageHeader eyebrow="SUIVI PHYSIQUE" title="Récupération" description="État de récupération établi par des règles transparentes (bien-être, sommeil, fatigue, charge)." actions={<TeamSelect value={teamId} onChange={setTeamId} />} />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement">
        {data && (
          <div className="staff-stack">
            <div className="kpi-grid kpi-grid-4">
              <KpiCard label="Bon état" value={data.counts.good} icon={HeartPulse} tone="green" />
              <KpiCard label="Attention" value={data.counts.attention} icon={Activity} tone="amber" />
              <KpiCard label="À surveiller" value={data.counts.watch} icon={TriangleAlert} tone="red" />
              <KpiCard label="Joueurs suivis" value={data.players.length} icon={Users} tone="slate" />
            </div>
            <section className="panel-card table-card">
              <div className="filter-bar" style={{ padding: "12px 14px 0" }}>
                <SelectInput aria-label="Statut" value={status} placeholder="Tous les statuts" options={Object.entries(recoveryStatusLabels).map(([value, label]) => ({ value, label }))} onChange={(e) => setStatus(e.target.value)} />
              </div>
              <div className="table-scroll">
                <table className="data-table compact-table">
                  <thead><tr><th className="sticky-name">Joueur</th><th>Statut</th><th>Disponibilité</th><th>Dernier score</th><th>z-score</th><th>Sommeil 7 j</th><th>Fatigue 7 j (préc.)</th><th>Courbatures 7 j</th><th>ACWR</th><th>Signaux</th></tr></thead>
                  <tbody>
                    {rows.map((p) => (
                      <tr key={p.player_id}>
                        <td className="sticky-name"><PlayerLink id={p.player_id} name={p.name} sub={positionText(p.position)} /></td>
                        <td><Badge tone={recoveryStatusTones[p.status]}>{recoveryStatusLabels[p.status]}</Badge></td>
                        <td><StaffAvailabilityBadge availability={p.availability} /></td>
                        <td>{p.score !== null && p.zone ? <Badge tone={zoneTones[p.zone]}>{p.score}/25</Badge> : "—"}<br /><small className="cell-sub">{p.last_date ? formatDate(p.last_date) : ""}</small></td>
                        <td>{dash(p.z_score, "", 2)}</td>
                        <td>{dash(p.sleep_7d, " h")}</td>
                        <td>{dash(p.fatigue_7d)} ({dash(p.fatigue_prev_7d)})</td>
                        <td>{dash(p.soreness_7d)}</td>
                        <td>{p.acwr_zone ? <Badge tone={acwrZoneTones[p.acwr_zone]}>{dash(p.acwr, "", 2)}</Badge> : "—"}</td>
                        <td>{p.signals.length ? <div className="chip-list">{p.signals.map((s) => <span key={s} className="chip">{s}</span>)}</div> : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <Disclaimer>{data.disclaimer}</Disclaimer>
            <RulesNote rules={data.rules} />
          </div>
        )}
      </QueryState>
    </div>
  );
}
