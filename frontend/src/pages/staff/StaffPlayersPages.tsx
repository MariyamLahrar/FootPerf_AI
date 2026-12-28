import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, HeartPulse, LayoutGrid, List, Lock, Ruler, Search, Shield, Stethoscope, Weight } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { AiPlayerPanel } from "../../components/ai/AiInsights";
import { cartesian, radar, radarReady, shortDay, statLabels, statText } from "../../components/player/charts";
import { RulesNote, scoreTone, SectionCard, TrendBadge } from "../../components/player/PlayerUI";
import { dash, ExportButtons, positionText, StaffAvailabilityBadge, StaffGate, TeamSelect } from "../../components/staff/StaffUI";
import { dimensionStatusLabel, IpgSection, UnscoredDimensionsNote } from "../../components/ipg/Ipg";
import { Avatar } from "../../components/ui/Avatar";
import { Badge, ResultPill } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput } from "../../components/ui/Field";
import { PageHeader } from "../../components/ui/PageHeader";
import { Pagination } from "../../components/ui/Pagination";
import { QueryState } from "../../components/ui/QueryState";
import { Tabs } from "../../components/ui/Tabs";
import { useDebounce } from "../../hooks/useDebounce";
import { attendanceLabels, footLabels, formatDate, formatDateTime, options, positionLabels, sportStatusLabels, trainingTypeLabels } from "../../lib/format";
import { acwrZoneLabels, acwrZoneTones, zoneLabels, zoneTones } from "../../lib/playerApi";
import { injuryStatusLabels, injuryStatusTones, reportPath, severityLabels, staffApi, useStaffContext } from "../../lib/staffApi";

const PAGE_SIZE = 12;

const SORTS = [
  { value: "number", label: "Numéro" },
  { value: "name", label: "Nom" },
  { value: "position", label: "Poste" },
  { value: "age", label: "Âge" },
  { value: "team", label: "Équipe" },
  { value: "availability", label: "Disponibilité" },
  { value: "minutes", label: "Minutes jouées" },
  { value: "goals", label: "Buts" },
];

export function StaffPlayersPage() {
  return (
    <StaffGate module="players">
      <PlayersContent />
    </StaffGate>
  );
}

function PlayersContent() {
  const { can } = useStaffContext();
  const [view, setView] = useState<"table" | "cards">("cards");
  const [search, setSearch] = useState("");
  const [teamId, setTeamId] = useState("");
  const [position, setPosition] = useState("");
  const [availability, setAvailability] = useState("");
  const [sort, setSort] = useState("number");
  const [order, setOrder] = useState("asc");
  const [page, setPage] = useState(1);
  const debounced = useDebounce(search);
  const query = useQuery({
    queryKey: ["staff", "players", debounced, teamId, position, availability, sort, order, page],
    queryFn: () => staffApi.players({ search: debounced, team_id: teamId, position, availability, sort, order, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });
  const reset = (setter: (v: string) => void) => (value: string) => {
    setter(value);
    setPage(1);
  };
  const showStats = can("view_performance");
  const showWellness = can("view_wellness");

  return (
    <div className="module-page">
      <PageHeader eyebrow="GESTION SPORTIVE" title="Joueurs" description="Joueurs de vos équipes affectées. Les sections visibles dépendent de votre profil." />
      {query.data && (
        <div className="kpi-grid kpi-grid-4" style={{ marginBottom: 14 }}>
          <div className="mini-stat"><small>Joueurs</small><strong>{query.data.total}</strong></div>
          <div className="mini-stat"><small>Disponibles</small><strong>{query.data.summary.available}</strong></div>
          <div className="mini-stat"><small>En reprise</small><strong>{query.data.summary.limited}</strong></div>
          <div className="mini-stat"><small>Indisponibles</small><strong>{query.data.summary.unavailable}</strong></div>
        </div>
      )}
      <section className="panel-card table-card">
        <div className="filter-bar">
          <label className="search-input">
            <Search size={16} />
            <input type="search" placeholder="Nom, prénom, numéro ou nationalité" value={search} aria-label="Rechercher un joueur" onChange={(e) => reset(setSearch)(e.target.value)} />
          </label>
          <TeamSelect value={teamId} onChange={reset(setTeamId)} />
          <SelectInput aria-label="Poste" value={position} placeholder="Tous les postes" options={options(positionLabels)} onChange={(e) => reset(setPosition)(e.target.value)} />
          <SelectInput
            aria-label="Disponibilité"
            value={availability}
            placeholder="Toute disponibilité"
            options={[{ value: "available", label: "Disponibles" }, { value: "limited", label: "En reprise" }, { value: "unavailable", label: "Indisponibles" }]}
            onChange={(e) => reset(setAvailability)(e.target.value)}
          />
          <SelectInput aria-label="Trier par" value={sort} options={SORTS.filter((s) => showStats || !["minutes", "goals"].includes(s.value))} onChange={(e) => reset(setSort)(e.target.value)} />
          <SelectInput aria-label="Ordre" value={order} options={[{ value: "asc", label: "Croissant" }, { value: "desc", label: "Décroissant" }]} onChange={(e) => reset(setOrder)(e.target.value)} />
          <div className="view-toggle" role="group" aria-label="Mode d’affichage">
            <button type="button" className={view === "table" ? "active" : ""} aria-pressed={view === "table"} title="Tableau" onClick={() => setView("table")}><List size={16} /></button>
            <button type="button" className={view === "cards" ? "active" : ""} aria-pressed={view === "cards"} title="Cartes" onClick={() => setView("cards")}><LayoutGrid size={16} /></button>
          </div>
        </div>
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement des joueurs">
          {query.data?.items.length === 0 ? (
            <div className="table-empty"><EmptyState title="Aucun joueur" description="Aucun joueur ne correspond à ces critères." /></div>
          ) : view === "table" ? (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>N°</th><th>Joueur</th><th>Poste</th><th>Équipe</th><th>Âge</th><th>Disponibilité</th>
                    {showStats && <><th>Matchs</th><th>Min.</th><th>Buts</th><th>PD</th><th>Passes</th></>}
                    {showWellness && <th>Bien-être</th>}
                  </tr>
                </thead>
                <tbody>
                  {query.data?.items.map((p) => (
                    <tr key={p.id}>
                      <td className="number-cell">{p.jersey_number ?? "—"}</td>
                      <td>
                        <Link to={`/staff/joueurs/${p.id}`} className="user-cell link-cell">
                          <Avatar name={`${p.first_name} ${p.last_name}`} src={p.photo} />
                          <div><strong>{p.first_name} {p.last_name}</strong><small>{p.nationality ?? "—"}</small></div>
                        </Link>
                      </td>
                      <td>{positionText(p.primary_position)}</td>
                      <td>{p.team_name ?? "—"}</td>
                      <td>{dash(p.age)}</td>
                      <td><StaffAvailabilityBadge availability={p.availability} /></td>
                      {showStats && <><td>{dash(p.stats?.matches)}</td><td>{dash(p.stats?.minutes)}</td><td>{dash(p.stats?.goals)}</td><td>{dash(p.stats?.assists)}</td><td>{dash(p.stats?.pass_accuracy, " %")}</td></>}
                      {showWellness && <td>{p.wellness ? <Badge tone={zoneTones[p.wellness.zone]}>{p.wellness.score}/25</Badge> : "—"}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="player-card-grid">
              {query.data?.items.map((p) => (
                <Link key={p.id} to={`/staff/joueurs/${p.id}`} className="player-card">
                  <span className="player-card-number">{p.jersey_number ?? "—"}</span>
                  <Avatar name={`${p.first_name} ${p.last_name}`} src={p.photo} size="xl" />
                  <strong>{p.first_name} {p.last_name}</strong>
                  <small>{positionText(p.primary_position)} · {p.team_name ?? "—"}</small>
                  <div className="player-card-meta">
                    <span>{p.age ? `${p.age} ans` : "—"}</span>
                    {showStats ? <span>{dash(p.stats?.minutes)} min</span> : <span>{p.height_cm ? `${p.height_cm} cm` : "—"}</span>}
                    {showStats ? <span>{dash(p.stats?.goals)} B · {dash(p.stats?.assists)} PD</span> : <span>{p.strong_foot ? footLabels[p.strong_foot] : "—"}</span>}
                  </div>
                  <StaffAvailabilityBadge availability={p.availability} />
                  {showWellness && p.wellness && <Badge tone={zoneTones[p.wellness.zone]}>Bien-être {p.wellness.score}/25</Badge>}
                </Link>
              ))}
            </div>
          )}
          {query.data && <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />}
        </QueryState>
      </section>
    </div>
  );
}

// ------------------------------------------------------------------ fiche 360
type DetailTab = "profile" | "statistics" | "performance" | "trainings" | "wellness" | "recovery" | "medical" | "ai";

const sectionLabels: Record<DetailTab, string> = {
  profile: "Profil",
  statistics: "Statistiques",
  performance: "Performances",
  trainings: "Entraînements et charge",
  wellness: "Bien-être",
  recovery: "Récupération",
  medical: "Médical",
  ai: "Analyse IA",
};

export function StaffPlayerDetailPage() {
  return (
    <StaffGate module="players">
      <PlayerDetailContent />
    </StaffGate>
  );
}

function PlayerDetailContent() {
  const { id = "" } = useParams();
  const { can } = useStaffContext();
  const [tab, setTab] = useState<DetailTab>("profile");
  const query = useQuery({ queryKey: ["staff", "player", id], queryFn: () => staffApi.player(id) });
  const data = query.data;
  // onglet IA : profils ayant au moins un module (le serveur filtre les modules et revérifie l'accès)
  const aiAllowed = can("view_performance") || (can("view_load") && can("view_wellness"));
  const tabs = data ? ([
    "profile",
    ...(["statistics", "performance", "trainings", "wellness", "recovery", "medical"] as DetailTab[]).filter((key) => data[key as keyof typeof data] !== undefined),
    ...(aiAllowed ? (["ai"] as DetailTab[]) : []),
  ] as DetailTab[]) : [];

  return (
    <div className="module-page">
      <Link to="/staff/joueurs" className="back-link"><ArrowLeft size={15} /> Joueurs</Link>
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {data && (
          <>
            <section className="panel-card detail-hero">
              <Avatar name={`${data.player.first_name} ${data.player.last_name}`} src={data.player.photo} size="xl" />
              <div className="detail-hero-copy">
                <div className="detail-hero-title">
                  <h1>{data.player.jersey_number ? `${data.player.jersey_number}. ` : ""}{data.player.first_name} {data.player.last_name}</h1>
                  <StaffAvailabilityBadge availability={data.availability} withDate />
                </div>
                <p>{positionText(data.player.primary_position)}{data.player.secondary_position ? ` / ${positionText(data.player.secondary_position)}` : ""} · {data.player.team_name ?? "—"}</p>
                <div className="hero-facts">
                  <span><CalendarDays size={14} /> {data.player.age ? `${data.player.age} ans` : "Âge non renseigné"}</span>
                  <span><Ruler size={14} /> {dash(data.player.height_cm, " cm")}</span>
                  <span><Weight size={14} /> {dash(data.player.weight_kg, " kg")}</span>
                  <span><Shield size={14} /> {sportStatusLabels[data.player.sport_status]}</span>
                </div>
              </div>
              {can("view_reports") && <ExportButtons path={reportPath.player(data.player.id)} />}
            </section>
            <div style={{ margin: "16px 0 12px" }}>
              <Tabs<DetailTab> value={tab} onChange={setTab} tabs={tabs.map((key) => ({ value: key, label: sectionLabels[key] }))} />
            </div>

            {tab === "profile" && (
              <div className="staff-two">
                <SectionCard title="Identité sportive" className="staff-section">
                  <dl className="locked-grid">
                    <div className="locked-row"><dt>Nationalité</dt><dd>{data.player.nationality ?? "—"}</dd></div>
                    <div className="locked-row"><dt>Date de naissance</dt><dd>{data.profile.birth_date ? formatDate(data.profile.birth_date) : "—"}</dd></div>
                    <div className="locked-row"><dt>Pied fort</dt><dd>{data.player.strong_foot ? footLabels[data.player.strong_foot] : "—"}</dd></div>
                    <div className="locked-row"><dt>Arrivée au club</dt><dd>{data.profile.joined_at ? formatDate(data.profile.joined_at) : "—"}</dd></div>
                    <div className="locked-row"><dt>Équipe</dt><dd>{[data.player.team_name, data.profile.team_category, data.profile.team_season].filter(Boolean).join(" · ") || "—"}</dd></div>
                  </dl>
                </SectionCard>
                <SectionCard title="Absences et disponibilité" icon={<HeartPulse size={15} />} subtitle="Informations partageables uniquement" className="staff-section">
                  {data.absences.length === 0 ? <EmptyState compact title="Aucune absence" description="Aucune absence enregistrée." /> : (
                    <ul className="recent-list">
                      {data.absences.map((a) => (
                        <li key={a.id}>
                          <div><strong>{a.label}</strong><small>Du {formatDate(a.start_date)}{a.end_date ? ` au ${formatDate(a.end_date)}` : " (date de fin non fixée)"}{a.note ? ` · ${a.note}` : ""}</small></div>
                          {a.is_active && <Badge tone="amber">En cours</Badge>}
                        </li>
                      ))}
                    </ul>
                  )}
                </SectionCard>
              </div>
            )}

            {tab === "statistics" && data.statistics && (
              <div className="staff-stack">
                <div className="stat-strip">
                  {["matches", "starts", "minutes", "goals", "assists", "pass_accuracy", "duel_success", "shot_accuracy", "xg", "defensive_actions_per90"].map((key) => (
                    <div key={key}><small>{statLabels[key]?.label ?? key}</small><strong>{statText(key, data.statistics!.totals[key as keyof typeof data.statistics.totals] as number | null)}</strong></div>
                  ))}
                </div>
                <section className="panel-card table-card">
                  {data.statistics.matches.length === 0 ? <div className="table-empty"><EmptyState title="Aucun match joué" description="Aucune statistique de match enregistrée." /></div> : (
                    <div className="table-scroll">
                      <table className="data-table compact-table">
                        <thead><tr><th>Date</th><th>Adversaire</th><th>Rés.</th><th>Tit.</th><th>Min</th><th>B</th><th>PD</th><th>Tirs</th><th>Passes</th><th>Duels</th><th>xG</th></tr></thead>
                        <tbody>
                          {data.statistics.matches.map((m) => (
                            <tr key={m.match_id}>
                              <td>{formatDate(m.kickoff_at)}</td>
                              <td><Link className="link-cell" to={`/staff/matchs/${m.match_id}`}>{m.opponent}</Link></td>
                              <td><ResultPill result={m.result} /></td>
                              <td>{m.is_starter ? "Oui" : "Non"}</td>
                              <td>{m.minutes}</td><td>{m.goals}</td><td>{m.assists}</td>
                              <td>{m.shots_on_target}/{m.shots}</td>
                              <td>{dash(m.derived.pass_accuracy, " %")}</td>
                              <td>{m.duels_won}/{m.duels}</td>
                              <td>{dash(m.xg, "", 2)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </section>
              </div>
            )}

            {tab === "performance" && data.performance && (
              <div className="staff-stack">
                <div className="staff-two">
                  <SectionCard title="Sept dimensions" subtitle={`Période récente (${data.performance.period_days} j) comparée à la précédente`} className="staff-section">
                    {radarReady(data.performance.dimensions) ? <Chart height={300} option={radar(data.performance.dimensions)} /> : <EmptyState compact title="Radar indisponible" description="Moins de trois dimensions disposent de données suffisantes." />}
                    <UnscoredDimensionsNote dimensions={data.performance.dimensions} />
                  </SectionCard>
                  <SectionCard title="Scores par dimension" className="staff-section">
                    <ul className="recent-list">
                      {data.performance.dimensions.map((d) => (
                        <li key={d.key}>
                          <div><strong>{d.label}</strong><small>{d.score_rule}</small></div>
                          {d.score !== null ? <Badge tone={scoreTone(d.score) === "navy" ? "navy" : scoreTone(d.score)}>{d.score.toFixed(0)}/100</Badge> : <span className={`dimension-status${d.status === "restricted" ? " is-restricted" : ""}`}>{dimensionStatusLabel(d)}</span>}
                        </li>
                      ))}
                    </ul>
                  </SectionCard>
                </div>
                <IpgSection ipg={data.performance.ipg} dimensions={data.performance.dimensions} />
                <RulesNote rules={data.performance.rules} />
              </div>
            )}

            {tab === "trainings" && data.trainings && (
              <div className="staff-stack">
                <div className="stat-strip">
                  <div><small>Présence</small><strong>{dash(data.trainings.summary.attendance_rate as number | null, " %")}</strong></div>
                  <div><small>Charge aiguë (7 j)</small><strong>{dash(data.trainings.summary.acute_load as number | null)}</strong></div>
                  <div><small>Charge chronique</small><strong>{dash(data.trainings.summary.chronic_load as number | null)}</strong></div>
                  <div><small>ACWR</small><strong>{dash(data.trainings.summary.acwr as number | null, "", 2)}</strong></div>
                  <div><small>Distance moyenne</small><strong>{dash(data.trainings.summary.avg_distance_km as number | null, " km")}</strong></div>
                  <div><small>Vitesse max</small><strong>{dash(data.trainings.summary.top_speed_kmh as number | null, " km/h")}</strong></div>
                </div>
                {data.trainings.summary.acwr_zone && <p className="muted-note">Zone ACWR : <Badge tone={acwrZoneTones[data.trainings.summary.acwr_zone as keyof typeof acwrZoneTones]}>{acwrZoneLabels[data.trainings.summary.acwr_zone as keyof typeof acwrZoneLabels]}</Badge></p>}
                <SectionCard title="Charge hebdomadaire (sRPE)" className="staff-section">
                  <Chart height={220} option={cartesian(data.trainings.weekly_load.map((w) => shortDay(w.week)), [{ name: "Charge", data: data.trainings.weekly_load.map((w) => w.load || null), type: "bar" }])} />
                </SectionCard>
                <section className="panel-card table-card">
                  <div className="table-scroll">
                    <table className="data-table compact-table">
                      <thead><tr><th>Date</th><th>Séance</th><th>Présence</th><th>Min</th><th>Distance</th><th>V. max</th><th>Sprints</th><th>RPE</th><th>sRPE</th></tr></thead>
                      <tbody>
                        {data.trainings.items.map((t) => (
                          <tr key={t.id}>
                            <td>{formatDateTime(t.starts_at)}</td>
                            <td><Link className="link-cell" to={`/staff/entrainements/${t.id}`}>{t.objective ?? trainingTypeLabels[t.type]}</Link></td>
                            <td>{t.attendance ? attendanceLabels[t.attendance.status] : "—"}</td>
                            <td>{dash(t.attendance?.minutes)}</td>
                            <td>{dash(t.attendance?.distance_km, " km", 2)}</td>
                            <td>{dash(t.attendance?.max_speed_kmh, " km/h")}</td>
                            <td>{dash(t.attendance?.sprints)}</td>
                            <td>{dash(t.attendance?.rpe)}</td>
                            <td>{dash(t.load)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
                <RulesNote rules={data.trainings.rules} />
              </div>
            )}

            {tab === "wellness" && data.wellness && (
              <div className="staff-stack">
                <div className="stat-strip">
                  <div><small>Score moyen 7 j</small><strong>{dash(data.wellness.averages_7d.score, "/25")}</strong></div>
                  <div><small>Sommeil 7 j</small><strong>{dash(data.wellness.averages_7d.sleep_hours, " h")}</strong></div>
                  <div><small>Fatigue 7 j</small><strong>{dash(data.wellness.averages_7d.fatigue, "/5")}</strong></div>
                  <div><small>Stress 7 j</small><strong>{dash(data.wellness.averages_7d.stress, "/5")}</strong></div>
                  <div><small>Réponses ({data.wellness.period_days} j)</small><strong>{data.wellness.completed_days}</strong></div>
                </div>
                <SectionCard title="Évolution" className="staff-section" subtitle="Réponses du joueur (lecture seule pour le staff)">
                  <Chart
                    height={240}
                    option={cartesian(
                      [...data.wellness.entries].reverse().map((e) => shortDay(e.entry_date)),
                      [
                        { name: "Score /25", data: [...data.wellness.entries].reverse().map((e) => e.score), area: true },
                        { name: "Fatigue /5", data: [...data.wellness.entries].reverse().map((e) => e.fatigue), yAxisIndex: 1, color: "#F59E0B" },
                      ],
                      { secondAxis: true },
                    )}
                  />
                </SectionCard>
                <section className="panel-card table-card">
                  <div className="table-scroll">
                    <table className="data-table compact-table">
                      <thead><tr><th>Date</th><th>Score</th><th>Sommeil</th><th>Fatigue</th><th>Courbatures</th><th>Stress</th><th>Humeur</th><th>Commentaire</th></tr></thead>
                      <tbody>
                        {data.wellness.entries.map((e) => (
                          <tr key={e.id}>
                            <td>{formatDate(e.entry_date)}</td>
                            <td><Badge tone={zoneTones[e.zone]}>{e.score}/25 · {zoneLabels[e.zone]}</Badge></td>
                            <td>{dash(e.sleep_hours, " h")}</td><td>{e.fatigue}</td><td>{e.soreness}</td><td>{e.stress}</td><td>{e.mood}</td>
                            <td>{can("view_wellness_comments") ? e.comment ?? "—" : <span className="confidential"><Lock size={12} /> Réservé</span>}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
                <RulesNote rules={data.wellness.rules} />
              </div>
            )}

            {tab === "recovery" && data.recovery && (
              <div className="staff-stack">
                <div className="trend-grid">
                  {Object.entries(data.recovery.trends).map(([key, t]) => (
                    <div key={key} className="panel-card trend-card">
                      <small>{{ score: "Score bien-être", sleep_hours: "Sommeil (h)", sleep_quality: "Qualité du sommeil", fatigue: "Fatigue", soreness: "Courbatures", stress: "Stress" }[key] ?? key}</small>
                      <strong>{dash(t.recent)}</strong>
                      <span>précédent : {dash(t.previous)} <TrendBadge trend={t.trend} lowerIsBetter={["fatigue", "soreness", "stress"].includes(key)} /></span>
                    </div>
                  ))}
                </div>
                <p className="staff-disclaimer">{data.recovery.disclaimer}</p>
                <RulesNote rules={data.recovery.rules} />
              </div>
            )}

            {tab === "ai" && aiAllowed && <AiPlayerPanel playerId={data.player.id} scope="staff" />}

            {tab === "medical" && data.medical && (
              <SectionCard title="Dossiers médicaux" icon={<Stethoscope size={15} />} subtitle="Accès réservé au staff médical — chaque consultation est tracée" className="staff-section">
                {data.medical.length === 0 ? <EmptyState compact title="Aucun dossier" description="Aucune blessure enregistrée pour ce joueur." /> : (
                  <ul className="recent-list">
                    {data.medical.map((injury) => (
                      <li key={injury.id}>
                        <div>
                          <Link to={`/staff/blessures/${injury.id}`}><strong>{injury.injury_type} — {injury.body_area}</strong></Link>
                          <small>Le {formatDate(injury.injury_date)} · gravité {severityLabels[injury.severity].toLowerCase()} · {injury.days_out} j d’absence</small>
                        </div>
                        <Badge tone={injuryStatusTones[injury.status]}>{injuryStatusLabels[injury.status]}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </SectionCard>
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}
