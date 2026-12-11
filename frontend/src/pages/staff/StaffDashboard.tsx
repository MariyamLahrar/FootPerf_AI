import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  Activity,
  CalendarDays,
  ChevronRight,
  Dumbbell,
  HeartPulse,
  Shield,
  ShieldAlert,
  TriangleAlert,
  Trophy,
  UserCheck,
  UserX,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import { cartesian, shortDay } from "../../components/player/charts";
import { SectionCard } from "../../components/player/PlayerUI";
import { dash, StaffGate } from "../../components/staff/StaffUI";
import { Badge, ResultPill } from "../../components/ui/Badge";
import { Chart, tooltipStyle } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { QueryState } from "../../components/ui/QueryState";
import { formatDate, formatDateTime, formatWeekday, relativeTime } from "../../lib/format";
import { staffApi, useStaffContext, type StaffEvent } from "../../lib/staffApi";

const PERIODS = [
  { value: "7", label: "7 derniers jours" },
  { value: "30", label: "30 derniers jours" },
  { value: "90", label: "90 derniers jours" },
];

function greeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Bonjour";
  if (hour < 18) return "Bon après-midi";
  return "Bonsoir";
}

export function EventCard({ event }: { event: StaffEvent }) {
  const date = new Date(event.starts_at);
  const to = event.kind === "match" ? `/staff/matchs/${event.id}` : `/staff/entrainements/${event.id}`;
  return (
    <Link to={to} className="staff-event">
      <span className="staff-event-date">
        <strong>{date.getDate()}</strong>
        <small>{formatWeekday(event.starts_at)}</small>
      </span>
      <span className="staff-event-copy">
        <strong>{event.title}</strong>
        <small>
          {formatDateTime(event.starts_at)} · {event.team_name}
          {event.kind === "match" ? (event.venue ? ` · ${event.venue}` : "") : event.location ? ` · ${event.location}` : ""}
        </small>
      </span>
      {event.kind === "match" ? <Badge tone="blue">Match</Badge> : <Badge tone="violet">Séance</Badge>}
      <ChevronRight size={16} color="#94a3b8" />
    </Link>
  );
}

export function StaffDashboard() {
  return (
    <StaffGate module="overview">
      <DashboardContent />
    </StaffGate>
  );
}

function DashboardContent() {
  const context = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const [season, setSeason] = useState("");
  const [days, setDays] = useState("30");
  const query = useQuery({
    queryKey: ["staff", "overview", teamId, season, days],
    queryFn: () => staffApi.overview({ team_id: teamId, season, days }),
    placeholderData: keepPreviousData,
  });
  const me = context.data;
  const data = query.data;

  return (
    <div className="module-page">
      {me && (
        <section className="panel-card staff-welcome">
          <div>
            <h1>{greeting()}, {me.member.first_name}</h1>
            <p>{me.member.responsibilities ?? "Votre espace de travail réunit les données de vos équipes affectées."}</p>
            <div className="chip-list">
              {me.teams.map((team) => <span key={team.id} className="chip">{team.name}</span>)}
              {me.teams.length === 0 && <span className="chip">Aucune équipe affectée</span>}
            </div>
          </div>
          <div className="staff-welcome-side">
            <span className="staff-profile-pill"><Shield size={13} /> {me.member.profile_label}</span>
            <div className="filter-bar">
              {me.teams.length > 1 && (
                <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes mes équipes" options={context.teamOptions} onChange={(e) => setTeamId(e.target.value)} />
              )}
              <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={me.seasons.map((s) => ({ value: s, label: s }))} onChange={(e) => setSeason(e.target.value)} />
              <SelectInput aria-label="Période" value={days} options={PERIODS} onChange={(e) => setDays(e.target.value)} />
            </div>
          </div>
        </section>
      )}

      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement du tableau de bord">
        {data && (
          <>
            <div className="kpi-grid kpi-grid-5">
              <KpiCard label="Équipes affectées" value={data.kpis.teams} icon={Shield} tone="slate" />
              <KpiCard label="Joueurs suivis" value={data.kpis.players} icon={Users} tone="blue" />
              <KpiCard label="Disponibles" value={data.kpis.available} icon={UserCheck} tone="green" footnote={data.kpis.limited ? `${data.kpis.limited} en reprise` : undefined} />
              <KpiCard label="Indisponibles" value={data.kpis.unavailable} icon={UserX} tone="red" />
              <KpiCard label="Matchs / séances (période)" value={`${data.kpis.matches} / ${data.kpis.trainings}`} icon={CalendarDays} tone="violet" footnote={`${data.kpis.season_matches} matchs sur la saison`} />
            </div>

            <div className="staff-two" style={{ marginTop: 14 }}>
              <SectionCard title="Prochaines échéances" icon={<CalendarDays size={15} />} subtitle="Prochain match et prochaine séance de vos équipes" className="staff-section">
                <div style={{ marginTop: 12 }}>
                  {data.next_match && <EventCard event={data.next_match} />}
                  {data.next_training && <EventCard event={data.next_training} />}
                  {!data.next_match && !data.next_training && <EmptyState compact title="Aucune échéance" description="Aucun match ni séance planifié." />}
                </div>
                {data.upcoming.length > 0 && (
                  <ul className="event-list">
                    {data.upcoming
                      .filter((e) => e.id !== data.next_match?.id && e.id !== data.next_training?.id)
                      .slice(0, 5)
                      .map((event) => (
                        <li key={`${event.kind}-${event.id}`}>
                          <Link to={event.kind === "match" ? `/staff/matchs/${event.id}` : `/staff/entrainements/${event.id}`}>
                            <strong>{event.title}</strong>
                            <small>{formatDateTime(event.starts_at)} · {event.team_name}</small>
                          </Link>
                        </li>
                      ))}
                  </ul>
                )}
              </SectionCard>
              <SectionCard title="Disponibilité" icon={<HeartPulse size={15} />} subtitle="Statuts partageables (aucun détail médical)" className="staff-section" actions={<Link className="panel-link" to="/staff/disponibilite">Voir</Link>}>
                {data.unavailable.length === 0 ? (
                  <EmptyState compact title="Effectif complet" description="Aucun joueur indisponible ou en reprise." />
                ) : (
                  <ul className="recent-list">
                    {data.unavailable.map((row) => (
                      <li key={row.player_id}>
                        <div>
                          <Link to={`/staff/joueurs/${row.player_id}`}><strong>{row.name}</strong></Link>
                          <small>{row.team_name}{row.until ? ` · retour prévu après le ${formatDate(row.until)}` : ""}</small>
                        </div>
                        <Badge tone={row.status === "limited" ? "amber" : "red"} dot>{row.label}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </SectionCard>
            </div>

            {data.performance && (
              <div className="staff-two" style={{ marginTop: 14 }}>
                <SectionCard title="Résultats et indicateurs collectifs" icon={<Trophy size={15} />} subtitle={`${data.performance.team.wins} V · ${data.performance.team.draws} N · ${data.performance.team.losses} D — buts ${data.performance.team.goals_for}-${data.performance.team.goals_against}`} className="staff-section">
                  {data.performance.matches.length ? (
                    <Chart
                      height={260}
                      option={cartesian(
                        data.performance.matches.map((m) => `${shortDay(m.date)} ${m.opponent.replace(" (fictif)", "")}`),
                        [
                          { name: "Buts marqués", data: data.performance.matches.map((m) => m.goals_for), type: "bar" },
                          { name: "Buts encaissés", data: data.performance.matches.map((m) => m.goals_against), type: "bar", color: "#EF4444" },
                          { name: "Précision des passes (%)", data: data.performance.matches.map((m) => m.pass_accuracy), yAxisIndex: 1, color: "#0F172A" },
                        ],
                        { secondAxis: true },
                      )}
                    />
                  ) : (
                    <EmptyState compact title="Aucun match joué" description="Aucun match joué sur la période." />
                  )}
                </SectionCard>
                <SectionCard title="Derniers résultats" icon={<Activity size={15} />} className="staff-section">
                  {data.recent_results.length === 0 ? (
                    <EmptyState compact title="Aucun résultat" description="Aucun match joué récemment." />
                  ) : (
                    <ul className="recent-list">
                      {data.recent_results.map((r) => (
                        <li key={r.match_id}>
                          <ResultPill result={r.result} />
                          <div>
                            <Link to={`/staff/matchs/${r.match_id}`}><strong>{r.opponent}</strong></Link>
                            <small>{formatDate(r.date)} · {r.team_name}</small>
                          </div>
                          <strong>{r.goals_for} - {r.goals_against}</strong>
                        </li>
                      ))}
                    </ul>
                  )}
                </SectionCard>
              </div>
            )}

            {(data.load || data.wellness) && (
              <div className="staff-two-even" style={{ marginTop: 14 }}>
                {data.load && (
                  <SectionCard title="Charge d’entraînement" icon={<Dumbbell size={15} />} subtitle={`ACWR moyen ${dash(data.load.summary.avg_acwr, "", 2)} · ${dash(data.load.summary.total_distance_km, " km")} parcourus`} className="staff-section" actions={<Link className="panel-link" to="/staff/charge">Détail</Link>}>
                    <Chart
                      height={240}
                      option={cartesian(
                        data.load.weekly.map((w) => shortDay(w.week)),
                        [{ name: "Charge hebdomadaire (sRPE)", data: data.load.weekly.map((w) => w.load || null), type: "bar" }],
                      )}
                    />
                  </SectionCard>
                )}
                {data.wellness && (
                  <SectionCard title="Bien-être de l’effectif" icon={<HeartPulse size={15} />} subtitle={`Taux de réponse du jour : ${dash(data.wellness.response_rate, " %")} · ${data.wellness.missing} questionnaire(s) manquant(s)`} className="staff-section" actions={<Link className="panel-link" to="/staff/bien-etre">Détail</Link>}>
                    <Chart
                      height={240}
                      option={cartesian(
                        data.wellness.series.map((p) => shortDay(p.date)),
                        [
                          { name: "Score moyen /25", data: data.wellness.series.map((p) => p.score ?? null), area: true },
                          { name: "Fatigue /5", data: data.wellness.series.map((p) => p.fatigue ?? null), yAxisIndex: 1, color: "#F59E0B" },
                        ],
                        { secondAxis: true },
                      )}
                    />
                  </SectionCard>
                )}
              </div>
            )}

            <div className="dashboard-columns" style={{ marginTop: 14 }}>
              <SectionCard title="Répartition par poste" icon={<Users size={15} />} className="list-card">
                {Object.keys(data.positions).length ? (
                  <Chart
                    height={210}
                    option={{
                      tooltip: { trigger: "item", ...tooltipStyle },
                      series: [{ type: "pie", radius: ["45%", "72%"], label: { fontSize: 10, color: "#475569" }, data: Object.entries(data.positions).map(([name, value]) => ({ name, value })) }],
                    }}
                  />
                ) : (
                  <EmptyState compact title="Aucun joueur" description="Aucun joueur dans vos équipes." />
                )}
              </SectionCard>
              <SectionCard title="Alertes" icon={<TriangleAlert size={15} />} subtitle="Règles documentées, aucune prédiction" className="list-card" actions={data.alerts ? <Link className="panel-link" to="/staff/alertes">Toutes</Link> : undefined}>
                {data.alerts ? (
                  data.alerts.items.length ? (
                    <ul className="alert-list">
                      {data.alerts.items.slice(0, 5).map((alert, index) => (
                        <li key={index}>
                          <span className={`alert-dot ${alert.level}`} />
                          <div>
                            <strong>{alert.title}{alert.player_name ? ` — ${alert.player_name}` : ""}</strong>
                            <small>{alert.detail} · règle : {alert.rule}</small>
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <EmptyState compact title="Aucune alerte" description="Aucune règle déclenchée." />
                  )
                ) : (
                  <p className="muted-note"><ShieldAlert size={13} /> Les alertes de charge et de bien-être ne concernent pas votre profil.</p>
                )}
              </SectionCard>
              <SectionCard title="Activités récentes" icon={<Activity size={15} />} className="list-card">
                {data.activities.length === 0 ? (
                  <EmptyState compact title="Aucune activité" description="Aucune action récente sur vos équipes." />
                ) : (
                  <ul className="activity-list">
                    {data.activities.slice(0, 7).map((a) => (
                      <li key={a.id}>
                        <span className="activity-dot" />
                        <div>
                          <strong>{a.summary}</strong>
                          <small>{relativeTime(a.created_at)}</small>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </SectionCard>
            </div>
          </>
        )}
      </QueryState>
    </div>
  );
}
