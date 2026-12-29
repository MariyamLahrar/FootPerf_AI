import { AiPlayerPanel } from "../../components/ai/AiInsights";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Footprints, Goal, Lock, Pencil, Route, Timer, Zap } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { Avatar } from "../../components/ui/Avatar";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { Chart, axisStyle, tooltipStyle } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { KpiCard } from "../../components/ui/KpiCard";
import { QueryState } from "../../components/ui/QueryState";
import { Tabs } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { adminApi } from "../../lib/adminApi";
import {
  absenceLabels,
  attendanceLabels,
  footLabels,
  formatDate,
  formatNumber,
  formatPercent,
  intensityLabels,
  positionLabels,
  sportStatusLabels,
  trainingTypeLabels,
} from "../../lib/format";
import { AvailabilityBadge, PlayerFormModal } from "./PlayersPage";
import { dimensionStatusLabel, IpgSection, UnscoredDimensionsNote } from "../../components/ipg/Ipg";
import { radar, radarReady } from "../../components/player/charts";

type TabValue = "matches" | "trainings" | "absences";

export function PlayerDetailPage() {
  const { id = "" } = useParams();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<TabValue>("matches");
  const [editing, setEditing] = useState(false);
  const query = useQuery({ queryKey: ["player", id], queryFn: () => adminApi.player(id) });
  const data = query.data;
  const totals = data?.season_totals;
  const training = data?.training_totals;

  const minutesChart = data && data.matches.length > 0 && (
    <Chart
      height={220}
      option={{
        tooltip: { trigger: "axis", ...tooltipStyle },
        grid: { left: 36, right: 16, top: 24, bottom: 28 },
        legend: { top: 0, right: 0, textStyle: { color: "#64748B", fontSize: 11 }, itemWidth: 10, itemHeight: 10 },
        xAxis: { type: "category", data: [...data.matches].reverse().map((m) => formatDate(m.kickoff_at)), ...axisStyle },
        yAxis: [{ type: "value", name: "", ...axisStyle }, { type: "value", show: false }],
        series: [
          { name: "Minutes", type: "bar", data: [...data.matches].reverse().map((m) => m.minutes), barMaxWidth: 26, itemStyle: { borderRadius: [5, 5, 0, 0], color: "#CBD5E1" } },
          { name: "Buts + passes D.", type: "line", yAxisIndex: 1, smooth: true, symbolSize: 7, data: [...data.matches].reverse().map((m) => m.goals + m.assists), itemStyle: { color: "#10B981" }, lineStyle: { width: 3 } },
        ],
      }}
    />
  );

  return (
    <div className="module-page">
      <Link to="/admin/joueurs" className="back-link"><ArrowLeft size={15} /> Tous les joueurs</Link>
      <QueryState isLoading={query.isLoading} error={query.error} label="Chargement de la fiche joueur">
        {data && (
          <>
            <section className="panel-card detail-hero player-hero">
              <div className="player-hero-photo">
                <Avatar name={`${data.player.first_name} ${data.player.last_name}`} src={data.player.photo} size="xl" />
                {data.player.jersey_number && <span className="player-hero-number">{data.player.jersey_number}</span>}
              </div>
              <div className="detail-hero-copy">
                <div className="detail-hero-title">
                  <h1>{data.player.first_name} {data.player.last_name}</h1>
                  {data.player.is_demo && <DemoBadge />}
                  {data.player.status === "archived" && <Badge tone="slate">Archivé</Badge>}
                </div>
                <p>
                  {positionLabels[data.player.primary_position]}
                  {data.player.secondary_position && ` / ${positionLabels[data.player.secondary_position]}`} ·{" "}
                  {data.player.team_id ? <Link className="link-cell" to={`/admin/equipes/${data.player.team_id}`}>{data.player.team_name}</Link> : "Sans équipe"}
                </p>
                <div className="hero-facts">
                  <span><small>Âge</small>{data.player.age ? `${data.player.age} ans` : "—"}</span>
                  <span><small>Nationalité</small>{data.player.nationality ?? "—"}</span>
                  <span><small>Taille</small>{data.player.height_cm ? `${data.player.height_cm} cm` : "—"}</span>
                  <span><small>Poids</small>{data.player.weight_kg ? `${formatNumber(data.player.weight_kg, 1)} kg` : "—"}</span>
                  <span><small>Pied fort</small>{data.player.strong_foot ? footLabels[data.player.strong_foot] : "—"}</span>
                  <span><small>Statut</small>{sportStatusLabels[data.player.sport_status]}</span>
                  <span><small>Intégration</small>{data.player.joined_at ? formatDate(data.player.joined_at) : "—"}</span>
                  <span><small>Compte</small>{data.player.user_email ?? "Non associé"}</span>
                </div>
              </div>
              <div className="detail-hero-actions">
                <AvailabilityBadge player={data.player} />
                <button type="button" className="btn btn-primary" onClick={() => setEditing(true)}><Pencil size={16} /> Modifier</button>
              </div>
            </section>

            <div className="kpi-grid kpi-grid-5">
              <KpiCard label="Matchs / titularisations" value={totals ? `${totals.matches} / ${totals.starts}` : "0"} icon={Timer} tone="blue" footnote={totals ? `${formatNumber(totals.minutes)} minutes jouées` : "Aucun match enregistré"} />
              <KpiCard label="Buts · Passes D." value={totals ? `${totals.goals} · ${totals.assists}` : "—"} icon={Goal} tone="green" footnote={totals?.goals_per90 != null ? `${formatNumber(totals.goals_per90, 2)} but / 90 min` : "Indicateur non calculable"} />
              <KpiCard label="Précision des passes" value={formatPercent(totals?.pass_accuracy)} icon={Footprints} tone="violet" footnote={totals ? `${totals.passes_completed}/${totals.passes_attempted} réussies` : undefined} />
              <KpiCard label="Charge d’entraînement" value={training ? `${formatNumber(training.training_load)} UA` : "—"} icon={Zap} tone="amber" footnote={training?.avg_rpe != null ? `RPE moyen ${formatNumber(training.avg_rpe, 1)}` : "Aucune séance"} />
              <KpiCard label="Distance cumulée" value={training ? `${formatNumber(training.training_distance_km, 1)} km` : "—"} icon={Route} tone="slate" footnote={training?.top_speed_kmh ? `Vitesse max ${formatNumber(training.top_speed_kmh, 1)} km/h` : undefined} />
            </div>

            {totals && (
              <div className="dashboard-grid">
                <section className="panel-card chart-card">
                  <div className="panel-heading"><div><h3>Temps de jeu et contributions</h3><p>Par match, du plus ancien au plus récent</p></div></div>
                  {minutesChart}
                </section>
                <section className="panel-card">
                  <div className="panel-heading"><div><h3>Indicateurs dérivés</h3><p>Calculés uniquement si les données existent</p></div></div>
                  <dl className="detail-list compact">
                    <div><dt>Précision des tirs</dt><dd>{formatPercent(totals.shot_accuracy)}</dd></div>
                    <div><dt>Taux de conversion</dt><dd>{formatPercent(totals.conversion_rate)}</dd></div>
                    <div><dt>Dribbles réussis</dt><dd>{formatPercent(totals.dribble_success)}</dd></div>
                    <div><dt>Duels gagnés</dt><dd>{formatPercent(totals.duel_success)}</dd></div>
                    <div><dt>xG / xA cumulés</dt><dd>{formatNumber(totals.xg, 2)} / {formatNumber(totals.xa, 2)}</dd></div>
                    <div><dt>Actions défensives / 90</dt><dd>{formatNumber(totals.defensive_actions_per90, 2)}</dd></div>
                    <div><dt>Cartons J / R</dt><dd>{totals.yellow_cards} / {totals.red_cards}</dd></div>
                    <div><dt>Présence entraînement</dt><dd>{formatPercent(training?.training_attendance_rate)}</dd></div>
                  </dl>
                </section>
              </div>
            )}

            <AdminPlayerIpg playerId={id} />

            <AdminPlayerAi playerId={id} />

            <section className="panel-card table-card">
              <div className="table-toolbar">
                <Tabs<TabValue>
                  value={tab}
                  onChange={setTab}
                  tabs={[
                    { value: "matches", label: "Matchs", count: data.matches.length },
                    { value: "trainings", label: "Entraînements", count: data.trainings.length },
                    { value: "absences", label: "Disponibilité", count: data.absences.length },
                  ]}
                />
              </div>
              {tab === "matches" && (data.matches.length === 0 ? <EmptyState title="Aucun match" description="Ce joueur n’a encore participé à aucun match enregistré." /> : (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead><tr><th>Date</th><th>Adversaire</th><th>Score</th><th>Rés.</th><th>Min</th><th>Buts</th><th>PD</th><th>Tirs</th><th>Passes</th><th>xG</th><th>Cartons</th></tr></thead>
                    <tbody>
                      {data.matches.map((m) => (
                        <tr key={m.match_id}>
                          <td className="muted-cell">{formatDate(m.kickoff_at)}</td>
                          <td><Link className="link-cell" to={`/admin/matchs/${m.match_id}`}><strong>{m.is_home ? "vs" : "@"} {m.opponent}</strong></Link> {!m.is_starter && <Badge tone="slate">Remplaçant</Badge>}</td>
                          <td className="number-cell">{m.score ?? "—"}</td>
                          <td><ResultPill result={m.result} /></td>
                          <td className="number-cell">{m.minutes}</td>
                          <td className="number-cell">{m.goals}</td>
                          <td className="number-cell">{m.assists}</td>
                          <td className="number-cell">{m.shots}</td>
                          <td className="number-cell">{m.passes_completed}/{m.passes_attempted} <small className="muted-cell">{formatPercent(m.derived.pass_accuracy)}</small></td>
                          <td className="number-cell">{formatNumber(m.xg, 2)}</td>
                          <td className="number-cell">{m.yellow_cards ? "🟨".repeat(m.yellow_cards) : ""}{m.red_cards ? "🟥" : ""}{!m.yellow_cards && !m.red_cards && "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
              {tab === "trainings" && (data.trainings.length === 0 ? <EmptyState title="Aucune séance" description="Aucune présence enregistrée pour ce joueur." /> : (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead><tr><th>Date</th><th>Séance</th><th>Présence</th><th>Min</th><th>Distance</th><th>V. max</th><th>Sprints</th><th>RPE</th><th>sRPE</th></tr></thead>
                    <tbody>
                      {data.trainings.map((t) => (
                        <tr key={t.session_id}>
                          <td><Link className="link-cell" to={`/admin/entrainements/${t.session_id}`}>{formatDate(t.starts_at)}</Link></td>
                          <td>{trainingTypeLabels[t.type]} · <span className="muted-cell">{intensityLabels[t.intensity]}</span></td>
                          <td><Badge tone={t.status === "present" ? "green" : t.status === "late" ? "amber" : "slate"}>{attendanceLabels[t.status]}</Badge></td>
                          <td className="number-cell">{t.minutes ?? "—"}</td>
                          <td className="number-cell">{t.distance_km != null ? `${formatNumber(t.distance_km, 2)} km` : "—"}</td>
                          <td className="number-cell">{t.max_speed_kmh != null ? `${formatNumber(t.max_speed_kmh, 1)} km/h` : "—"}</td>
                          <td className="number-cell">{t.sprints ?? "—"}</td>
                          <td className="number-cell">{t.rpe ?? "—"}</td>
                          <td className="number-cell"><strong>{t.srpe ?? "—"}</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
              {tab === "absences" && (data.absences.length === 0 ? <EmptyState title="Aucune indisponibilité" description="Aucune absence n’a été déclarée pour ce joueur." /> : (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead><tr><th>Motif</th><th>Début</th><th>Fin</th><th>Statut</th><th>Note</th></tr></thead>
                    <tbody>
                      {data.absences.map((a) => (
                        <tr key={a.id}>
                          <td>{absenceLabels[a.type]}</td>
                          <td>{formatDate(a.start_date)}</td>
                          <td>{a.end_date ? formatDate(a.end_date) : "Indéterminée"}</td>
                          <td>{a.is_active ? <Badge tone="red" dot>En cours</Badge> : <Badge tone="slate">Terminée</Badge>}</td>
                          <td className="muted-cell">{a.confidential ? <span className="confidential"><Lock size={13} /> Détails réservés au staff médical</span> : a.note ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </section>

            {editing && (
              <PlayerFormModal
                player={data.player}
                onClose={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  void queryClient.invalidateQueries({ queryKey: ["player", id] });
                  void queryClient.invalidateQueries({ queryKey: ["players"] });
                  toast.success("Profil mis à jour.");
                }}
              />
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}

/** Sept dimensions et IPG (45 derniers jours) : charge a part pour ne pas ralentir la fiche. */
function AdminPlayerIpg({ playerId }: { playerId: string }) {
  const query = useQuery({ queryKey: ["player", playerId, "ipg"], queryFn: () => adminApi.playerPerformance(playerId, 45) });
  return (
    <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul de l’IPG">
      {query.data && (
        <>
          <div className="dashboard-grid">
            <section className="panel-card chart-card">
              <div className="panel-heading"><div><h3>Sept dimensions</h3><p>45 derniers jours comparés aux 45 précédents</p></div></div>
              {radarReady(query.data.dimensions) ? <Chart height={300} option={radar(query.data.dimensions)} /> : <EmptyState compact title="Radar indisponible" description="Moins de trois dimensions disposent de données suffisantes." />}
              <UnscoredDimensionsNote dimensions={query.data.dimensions} />
            </section>
            <section className="panel-card">
              <div className="panel-heading"><div><h3>Scores par dimension</h3><p>Sur 100 ; une dimension sans données suffisantes n’est pas notée</p></div></div>
              <dl className="detail-list compact">
                {query.data.dimensions.map((d) => (
                  <div key={d.key}><dt>{d.label}</dt><dd>{d.score !== null ? `${Math.round(d.score)}/100` : dimensionStatusLabel(d)}</dd></div>
                ))}
              </dl>
            </section>
          </div>
          <IpgSection ipg={query.data.ipg} dimensions={query.data.dimensions} />
        </>
      )}
    </QueryState>
  );
}

/** Analyse IA calculee a la demande (chargement des modeles au premier appel). */
function AdminPlayerAi({ playerId }: { playerId: string }) {
  const [open, setOpen] = useState(false);
  return (
    <section className="panel-card">
      <div className="section-heading">
        <div>
          <h2>Analyse IA</h2>
          <p>Profil de jeu et estimation expérimentale de performance. Vigilance, écarts de fatigue et bien-être individuels sont réservés au staff habilité (aucune donnée médicale ni de bien-être).</p>
        </div>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setOpen((v) => !v)}>
          {open ? "Masquer" : "Afficher l’analyse IA"}
        </button>
      </div>
      {open && <AiPlayerPanel playerId={playerId} scope="admin" />}
    </section>
  );
}
