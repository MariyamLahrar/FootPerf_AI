import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, Dumbbell, Shield, Trophy, Users } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { cartesian, shortDay } from "../../components/player/charts";
import { localDay, MonthCalendar, SectionCard, type CalendarMark } from "../../components/player/PlayerUI";
import { dash, ExportButtons, PlayerLink, positionText, StaffAvailabilityBadge, StaffGate, TeamSelect } from "../../components/staff/StaffUI";
import { Avatar } from "../../components/ui/Avatar";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { Tabs } from "../../components/ui/Tabs";
import {
  formatDate,
  formatDateTime,
  intensityLabels,
  matchStatusLabels,
  trainingStatusLabels,
  trainingTypeLabels,
} from "../../lib/format";
import { reportPath, staffApi, useStaffContext, type StaffEvent } from "../../lib/staffApi";
import { EventCard } from "./StaffDashboard";

// ------------------------------------------------------------------ mes equipes
export function StaffTeamsPage() {
  return (
    <StaffGate module="teams">
      <TeamsContent />
    </StaffGate>
  );
}

function TeamsContent() {
  const query = useQuery({ queryKey: ["staff", "teams"], queryFn: staffApi.teams });
  return (
    <div className="module-page">
      <PageHeader eyebrow="ESPACE DE TRAVAIL" title="Mes équipes" description="Équipes qui vous sont affectées par l’administrateur. Vous n’accédez qu’à leurs données." />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data?.length === 0 ? (
          <section className="panel-card"><EmptyState title="Aucune équipe affectée" description="Contactez l’administrateur pour être affecté à une équipe." /></section>
        ) : (
          <div className="card-grid">
            {query.data?.map((team) => (
              <Link key={team.id} to={`/staff/equipes/${team.id}`} className="panel-card team-card">
                <div className="team-card-head">
                  <Avatar name={team.name} src={team.logo} size="lg" square />
                  <div>
                    <h3>{team.name}</h3>
                    <p>{[team.category, team.season].filter(Boolean).join(" · ")}</p>
                  </div>
                </div>
                {team.competition && <p className="team-card-competition">{team.competition}</p>}
                <div className="team-card-stats">
                  <div><strong>{team.players_count}</strong><small>joueurs</small></div>
                  <div><strong>{team.availability.available}</strong><small>disponibles</small></div>
                  <div><strong>{team.record.wins}-{team.record.draws}-{team.record.losses}</strong><small>V-N-D ({team.record.played} joués)</small></div>
                  <div><strong>{team.availability.unavailable + team.availability.limited}</strong><small>indispo. / en reprise</small></div>
                </div>
                <div className="chip-list">
                  {team.staff.map((member) => <span key={member.id} className="chip">{member.name} · {member.profile_label}</span>)}
                </div>
                {team.next_matches[0] && <small className="cell-sub">Prochain match : {team.next_matches[0].title} — {formatDateTime(team.next_matches[0].starts_at)}</small>}
              </Link>
            ))}
          </div>
        )}
      </QueryState>
    </div>
  );
}

type TeamTab = "roster" | "matches" | "trainings" | "calendar" | "performance";

export function StaffTeamDetailPage() {
  return (
    <StaffGate module="teams">
      <TeamDetailContent />
    </StaffGate>
  );
}

function TeamDetailContent() {
  const { id = "" } = useParams();
  const { can } = useStaffContext();
  const [tab, setTab] = useState<TeamTab>("roster");
  const query = useQuery({ queryKey: ["staff", "team", id], queryFn: () => staffApi.team(id) });
  const team = query.data;
  return (
    <div className="module-page">
      <Link to="/staff/equipes" className="back-link"><ArrowLeft size={15} /> Mes équipes</Link>
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {team && (
          <>
            <section className="panel-card detail-hero">
              <Avatar name={team.name} src={team.logo} size="xl" square />
              <div className="detail-hero-copy">
                <div className="detail-hero-title"><h1>{team.name}</h1></div>
                <p>{[team.category, team.season, team.competition].filter(Boolean).join(" · ")}</p>
                <div className="hero-facts">
                  <span><Users size={14} /> {team.players_count} joueurs</span>
                  <span><Trophy size={14} /> {team.record.wins} V · {team.record.draws} N · {team.record.losses} D</span>
                  <span><Shield size={14} /> {team.staff.map((s) => `${s.name} (${s.profile_label})`).join(", ") || "—"}</span>
                </div>
              </div>
              {can("view_reports") && <ExportButtons path={reportPath.team(team.id)} />}
            </section>
            <div className="stat-strip" style={{ marginTop: 14 }}>
              <div><small>Disponibles</small><strong>{team.availability.available}</strong></div>
              <div><small>En reprise</small><strong>{team.availability.limited}</strong></div>
              <div><small>Indisponibles</small><strong>{team.availability.unavailable}</strong></div>
              {Object.entries(team.positions).map(([group, count]) => <div key={group}><small>{group}</small><strong>{count}</strong></div>)}
            </div>
            <div style={{ margin: "16px 0 12px" }}>
              <Tabs<TeamTab>
                value={tab}
                onChange={setTab}
                tabs={[
                  { value: "roster", label: "Effectif", count: team.roster.length },
                  { value: "matches", label: "Matchs", count: team.matches.length },
                  { value: "trainings", label: "Entraînements", count: team.trainings.length },
                  { value: "calendar", label: "Calendrier" },
                  ...(team.performance ? [{ value: "performance" as const, label: "Performances" }] : []),
                ]}
              />
            </div>
            {tab === "roster" && (
              <section className="panel-card table-card">
                <div className="table-scroll">
                  <table className="data-table">
                    <thead><tr><th>N°</th><th>Joueur</th><th>Poste</th><th>Âge</th><th>Disponibilité</th>{team.roster.some((p) => p.stats) && <><th>Matchs</th><th>Minutes</th><th>Buts</th><th>PD</th></>}</tr></thead>
                    <tbody>
                      {team.roster.map((p) => (
                        <tr key={p.id}>
                          <td className="number-cell">{p.jersey_number ?? "—"}</td>
                          <td><PlayerLink id={p.id} name={`${p.first_name} ${p.last_name}`} photo={p.photo} sub={p.nationality} /></td>
                          <td>{positionText(p.primary_position)}</td>
                          <td>{dash(p.age)}</td>
                          <td><StaffAvailabilityBadge availability={p.availability} /></td>
                          {p.stats && <><td>{p.stats.matches}</td><td>{p.stats.minutes}</td><td>{p.stats.goals}</td><td>{p.stats.assists}</td></>}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}
            {tab === "matches" && (
              <section className="panel-card table-card">
                {team.matches.length === 0 ? <div className="table-empty"><EmptyState title="Aucun match" description="Aucun match pour cette équipe." /></div> : (
                  <div className="table-scroll">
                    <table className="data-table">
                      <thead><tr><th>Date</th><th>Adversaire</th><th>Compétition</th><th>Statut</th><th>Score</th></tr></thead>
                      <tbody>
                        {team.matches.map((m) => (
                          <tr key={m.id}>
                            <td>{formatDateTime(m.kickoff_at)}</td>
                            <td><Link className="link-cell" to={`/staff/matchs/${m.id}`}><strong>{m.is_home ? "vs" : "@"} {m.opponent}</strong></Link> {m.is_demo && <DemoBadge />}</td>
                            <td>{m.competition ?? "—"}</td>
                            <td>{matchStatusLabels[m.status]}</td>
                            <td>{m.status === "played" ? <><ResultPill result={m.result} /> {m.goals_for}-{m.goals_against}</> : "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            )}
            {tab === "trainings" && (
              <section className="panel-card table-card">
                {team.trainings.length === 0 ? <div className="table-empty"><EmptyState title="Aucune séance" description="Aucune séance pour cette équipe." /></div> : (
                  <div className="table-scroll">
                    <table className="data-table">
                      <thead><tr><th>Date</th><th>Séance</th><th>Type</th><th>Intensité</th><th>Statut</th><th>Présents</th></tr></thead>
                      <tbody>
                        {team.trainings.map((t) => (
                          <tr key={t.id}>
                            <td>{formatDateTime(t.starts_at)}</td>
                            <td><Link className="link-cell" to={`/staff/entrainements/${t.id}`}><strong>{t.objective ?? trainingTypeLabels[t.type]}</strong></Link></td>
                            <td>{trainingTypeLabels[t.type]}</td>
                            <td>{intensityLabels[t.intensity]}</td>
                            <td>{trainingStatusLabels[t.status]}</td>
                            <td>{t.participants ? `${t.present}/${t.participants}` : "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            )}
            {tab === "calendar" && <CalendarView events={team.calendar} />}
            {tab === "performance" && team.performance && (
              <div className="staff-two">
                <SectionCard title="Résultats match par match" icon={<Trophy size={15} />} className="staff-section">
                  <Chart
                    option={cartesian(
                      team.performance.series.map((m) => `${shortDay(m.date)} ${m.opponent.replace(" (fictif)", "")}`),
                      [
                        { name: "Buts marqués", data: team.performance.series.map((m) => m.goals_for), type: "bar" },
                        { name: "Buts encaissés", data: team.performance.series.map((m) => m.goals_against), type: "bar", color: "#EF4444" },
                      ],
                    )}
                  />
                </SectionCard>
                <SectionCard title="Indicateurs collectifs" icon={<Users size={15} />} className="staff-section">
                  <div className="stat-strip" style={{ marginTop: 12 }}>
                    <div><small>Buts pour / contre</small><strong>{team.performance.goals_for} / {team.performance.goals_against}</strong></div>
                    <div><small>Précision passes</small><strong>{dash(team.performance.pass_accuracy, " %")}</strong></div>
                    <div><small>Duels gagnés</small><strong>{dash(team.performance.duel_success, " %")}</strong></div>
                    <div><small>Tirs cadrés</small><strong>{dash(team.performance.shot_accuracy, " %")}</strong></div>
                  </div>
                  <h4 className="sub-heading" style={{ marginTop: 16 }}>Meilleurs contributeurs</h4>
                  <ul className="recent-list">
                    {team.performance.top_contributors.map((c) => (
                      <li key={c.player_id}>
                        <div><Link to={`/staff/joueurs/${c.player_id}`}><strong>{c.name}</strong></Link><small>{c.minutes} min</small></div>
                        <Badge tone="green">{c.goals} B · {c.assists} PD</Badge>
                      </li>
                    ))}
                  </ul>
                </SectionCard>
              </div>
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}

// ------------------------------------------------------------------ calendrier
function CalendarView({ events }: { events: StaffEvent[] }) {
  const marks = useMemo(() => {
    const result: Record<string, CalendarMark[]> = {};
    for (const event of events) {
      const key = localDay(event.starts_at);
      const tone: CalendarMark["tone"] = event.status === "cancelled" ? "slate" : event.kind === "match" ? "blue" : "green";
      (result[key] ??= []).push({ tone, label: `${event.kind === "match" ? "Match" : "Séance"} : ${event.title}` });
    }
    return result;
  }, [events]);
  const now = Date.now();
  const upcoming = events.filter((e) => new Date(e.starts_at).getTime() >= now - 3 * 3600_000).slice(0, 12);
  const past = events.filter((e) => new Date(e.starts_at).getTime() < now - 3 * 3600_000).slice(-6).reverse();
  return (
    <div className="staff-two">
      <SectionCard title="Calendrier mensuel" icon={<CalendarDays size={15} />} subtitle="Bleu : match · vert : séance · gris : annulé" className="staff-section">
        <MonthCalendar marks={marks} />
      </SectionCard>
      <SectionCard title="À venir" icon={<Dumbbell size={15} />} className="staff-section">
        {upcoming.length === 0 ? <EmptyState compact title="Rien de planifié" description="Aucun événement à venir." /> : (
          <div style={{ marginTop: 12 }}>{upcoming.map((e) => <EventCard key={`${e.kind}-${e.id}`} event={e} />)}</div>
        )}
        {past.length > 0 && (
          <>
            <div className="cal-list-day">Récemment</div>
            <ul className="event-list">
              {past.map((e) => (
                <li key={`${e.kind}-${e.id}`}>
                  <Link to={e.kind === "match" ? `/staff/matchs/${e.id}` : `/staff/entrainements/${e.id}`}>
                    <strong>{e.title} {e.score && <Badge tone="slate">{e.score}</Badge>}</strong>
                    <small>{formatDate(e.starts_at)} · {e.team_name} · {e.kind === "match" ? matchStatusLabels[e.status as keyof typeof matchStatusLabels] : trainingStatusLabels[e.status as keyof typeof trainingStatusLabels]}</small>
                  </Link>
                </li>
              ))}
            </ul>
          </>
        )}
      </SectionCard>
    </div>
  );
}

export function StaffCalendarPage() {
  return (
    <StaffGate module="calendar">
      <CalendarContent />
    </StaffGate>
  );
}

function CalendarContent() {
  const [teamId, setTeamId] = useState("");
  const query = useQuery({ queryKey: ["staff", "calendar", teamId], queryFn: () => staffApi.calendar({ team_id: teamId }) });
  return (
    <div className="module-page">
      <PageHeader eyebrow="ESPACE DE TRAVAIL" title="Calendrier" description="Matchs et séances de vos équipes affectées, issus de la base de données." actions={<TeamSelect value={teamId} onChange={setTeamId} />} />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && <CalendarView events={query.data} />}
      </QueryState>
    </div>
  );
}
