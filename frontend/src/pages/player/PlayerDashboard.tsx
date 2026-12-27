import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BatteryMedium,
  CalendarCheck,
  CalendarDays,
  ChevronRight,
  Clock,
  Crosshair,
  Dumbbell,
  Footprints,
  Gauge,
  Goal,
  HeartPulse,
  Lightbulb,
  MapPin,
  Moon,
  Radar,
  Shield,
  Swords,
  Target,
  Timer,
  Trophy,
} from "lucide-react";
import { Link } from "react-router-dom";
import { AreaChart, BarChart, LineChart, RadarChart } from "../../components/charts";
import { diff, Meter, Panel, PanelLink, PitchPattern, Segmented } from "../../components/dashboard/Dash";
import { statLabels, statText, shortDay } from "../../components/player/charts";
import { NotificationIcon, PlayerQuery, show } from "../../components/player/PlayerUI";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { KpiCard } from "../../components/ui/KpiCard";
import { absenceLabels, formatDate, formatDateTime, formatWeekday, intensityLabels, positionLabels, relativeTime, trainingTypeLabels } from "../../lib/format";
import { acwrZoneLabels, acwrZoneTones, goalStatusLabels, playerApi, type PlayerDashboard as Data } from "../../lib/playerApi";

const focusIcons: Record<string, typeof Activity> = {
  pass_accuracy: Footprints,
  duel_success: Swords,
  defensive_actions_per90: Shield,
  shot_accuracy: Crosshair,
  xg: Target,
};

const RECOVERY_ITEMS: { key: string; label: string; unit: string; invert?: boolean }[] = [
  { key: "score", label: "Bien-être", unit: "/25" },
  { key: "sleep_hours", label: "Sommeil", unit: " h" },
  { key: "fatigue", label: "Fatigue", unit: "/5", invert: true },
  { key: "soreness", label: "Douleurs", unit: "/5", invert: true },
  { key: "stress", label: "Stress", unit: "/5", invert: true },
];

function greeting(): string {
  const hour = new Date().getHours();
  return hour < 18 ? "Bonjour" : "Bonsoir";
}

export function PlayerDashboard() {
  const query = useQuery({ queryKey: ["player", "dashboard"], queryFn: playerApi.dashboard });
  return (
    <div className="module-page player-page">
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && <DashboardContent data={query.data} />}
      </PlayerQuery>
    </div>
  );
}

function DashboardContent({ data }: { data: Data }) {
  const { profile, kpis, charts } = data;
  const name = `${profile.first_name} ${profile.last_name}`;
  const [wellnessView, setWellnessView] = useState<"score" | "fatigue" | "sleep">("score");
  const goals = useQuery({ queryKey: ["player", "goals"], queryFn: playerApi.goals });
  const recovery = useQuery({ queryKey: ["player", "recovery"], queryFn: playerApi.recovery });
  // Indicateurs adaptes au poste : uniquement ceux calcules par l'API pour le tableau de bord.
  const focus = data.focus.filter((key) => key in kpis && !["goals", "assists", "minutes", "matches", "pass_accuracy"].includes(key)).slice(0, 1);
  const matchLabels = charts.matches.map((m) => `${shortDay(m.kickoff_at)} ${m.opponent.replace(/\s*\(fictif\)/, "")}`);
  const available = profile.availability.status === "available";
  const activeGoals = (goals.data ?? []).filter((g) => g.status !== "archived").slice(0, 4);
  const trends = recovery.data?.trends ?? {};
  const fatigueTrend = trends.fatigue;

  return (
    <div className="dash">
      <section className="player-hero-card dash-hero player-hero-v2">
        <PitchPattern />
        <div className="dash-hero-main">
          <div className="hero-avatar">
            {profile.photo ? <img src={profile.photo} alt={name} /> : name.split(" ").map((p) => p[0]).join("").slice(0, 2)}
            {profile.jersey_number !== null && <b title="Numéro de maillot">{profile.jersey_number}</b>}
          </div>
          <div className="dash-hero-copy">
            <span className="player-hero-greeting dash-hero-eyebrow">{greeting()}, {profile.first_name}</span>
            <h1>{name} {profile.is_demo && <DemoBadge />}</h1>
            <div className="dash-hero-chips">
              <span className="hero-chip"><Shield size={12} /> {profile.team_name ?? "Sans équipe"}</span>
              <span className="hero-chip"><Activity size={12} /> {positionLabels[profile.primary_position]} · {profile.position_group}</span>
              {profile.jersey_number !== null && <span className="hero-chip">N° {profile.jersey_number}</span>}
              {data.season && <span className="hero-chip"><CalendarDays size={12} /> Saison {data.season}</span>}
              <span className={`hero-chip ${available ? "is-green" : "is-red"}`}>
                {available
                  ? "Disponible"
                  : `${profile.availability.reason ? absenceLabels[profile.availability.reason] : "Indisponible"}${profile.availability.until ? ` · jusqu’au ${formatDate(profile.availability.until)}` : ""}`}
              </span>
              <span className={`hero-chip ${data.wellness_today ? "is-green" : "is-amber"}`}>
                {data.wellness_today ? "Questionnaire du jour complété" : "Questionnaire du jour à compléter"}
              </span>
            </div>
          </div>
        </div>
        <div className="dash-hero-side">
          <div className="hero-stat-row">
            <div className="hero-stat"><small>Matchs</small><strong>{kpis.matches}</strong></div>
            <div className="hero-stat"><small>Minutes</small><strong>{kpis.minutes.toLocaleString("fr-FR")}</strong></div>
            <div className="hero-stat"><small>Buts · PD</small><strong>{kpis.goals} · {kpis.assists}</strong></div>
          </div>
          {!data.wellness_today && (
            <Link to="/player/bien-etre" className="hero-cta player-hero-cta">
              <HeartPulse size={18} />
              <span><strong>Comment vous sentez-vous ?</strong><small>Questionnaire de bien-être (1 min)</small></span>
              <ChevronRight size={16} />
            </Link>
          )}
        </div>
      </section>

      <div className="kpi-grid kpi-grid-4 player-kpis">
        <KpiCard label="Matchs joués" value={kpis.matches} icon={CalendarCheck} tone="green" footnote={`${kpis.starts} titularisation${kpis.starts > 1 ? "s" : ""}`} to="/player/matchs" />
        <KpiCard label="Minutes jouées" value={kpis.minutes.toLocaleString("fr-FR")} unit=" min" icon={Clock} tone="blue" footnote="Saison en cours" trend={charts.matches.map((m) => m.minutes)} hint="Minutes cumulées sur la saison ; la mini-courbe montre les minutes de chaque match." />
        <KpiCard label="Buts · Passes D." value={`${kpis.goals} · ${kpis.assists}`} icon={Goal} tone="violet" footnote={kpis.xg !== null ? `xG cumulé ${show(kpis.xg, "", 2)}` : "xG non renseigné"} trend={charts.matches.map((m) => m.goals + m.assists)} to="/player/statistiques" />
        <KpiCard label="Précision des passes" value={kpis.pass_accuracy === null ? null : show(kpis.pass_accuracy)} unit=" %" icon={Footprints} tone="green" footnote="Moyenne de la saison" trend={charts.matches.map((m) => m.derived.pass_accuracy)} hint="Passes réussies / passes tentées, sur l’ensemble des matchs joués." />
        <KpiCard label="Présence entraînements" value={kpis.training_attendance_rate === null ? null : show(kpis.training_attendance_rate)} unit=" %" icon={Dumbbell} tone="slate" footnote={`${kpis.trainings_completed} séance(s) réalisée(s)`} to="/player/entrainements" />
        <KpiCard
          label="Charge aiguë (7 j)"
          value={kpis.acute_load === null ? null : show(kpis.acute_load, "", 0)}
          unit=" UA"
          icon={Gauge}
          tone={kpis.acwr_zone === "high" ? "red" : kpis.acwr_zone === "watch" ? "amber" : "green"}
          footnote={kpis.acwr !== null && kpis.acwr_zone ? `ACWR ${show(kpis.acwr, "", 2)} · ${acwrZoneLabels[kpis.acwr_zone]}` : "ACWR : données insuffisantes"}
          trend={charts.weekly_load.map((w) => w.load || null)}
          hint="Somme des charges sRPE (RPE × minutes) des 7 derniers jours. Indicateur descriptif, non médical."
        />
        <KpiCard
          label="Fatigue déclarée"
          value={kpis.fatigue !== null ? kpis.fatigue : null}
          unit="/5"
          icon={BatteryMedium}
          tone={kpis.fatigue !== null && kpis.fatigue >= 4 ? "red" : "amber"}
          footnote={kpis.fatigue_date ? `Réponse du ${formatWeekday(kpis.fatigue_date)}` : "Aucun questionnaire"}
          trend={charts.wellness.map((w) => w.fatigue)}
          delta={fatigueTrend ? { value: diff(fatigueTrend.recent, fatigueTrend.previous), label: "moy. 7 j vs 7 j préc.", invert: true } : undefined}
          to="/player/recuperation"
        />
        {focus.map((key) => (
          <KpiCard
            key={key}
            label={statLabels[key]?.label ?? key}
            value={statText(key, kpis[key as keyof typeof kpis] as number | null)}
            icon={focusIcons[key] ?? Target}
            tone="green"
            footnote={`Indicateur clé · ${data.position_group}`}
          />
        ))}
      </div>

      <div className="dash-grid">
        <Panel span={8} icon={Activity} title="Évolution de mes performances" subtitle="Précision des passes et duels gagnés par match (%)" className="chart-card">
          <AreaChart
            height={250}
            unit="%"
            yMax={100}
            exportName="mes-performances"
            categories={matchLabels}
            series={[
              { name: "Passes réussies", data: charts.matches.map((m) => m.derived.pass_accuracy) },
              { name: "Duels gagnés", data: charts.matches.map((m) => m.derived.duel_success), color: "#3B82F6" },
            ]}
            emptyLabel="Vos courbes apparaîtront après votre premier match."
          />
        </Panel>
        <Panel span={4} icon={Radar} title="Mes dimensions" subtitle="Scores 0-100 par règles explicites (45 j vs 45 j précédents)" className="chart-card" actions={<PanelLink to="/player/performances">Détails</PanelLink>}>
          <RadarChart
            height={250}
            indicators={charts.dimensions.map((d) => d.label)}
            series={[
              { name: "Période récente", values: charts.dimensions.map((d) => d.score), color: "#10B981" },
              ...(charts.dimensions.filter((d) => d.score !== null).every((d) => d.previous_score !== null)
                ? [{ name: "Période précédente", values: charts.dimensions.map((d) => (d.score === null ? null : d.previous_score)), color: "#0F172A", dashed: true }]
                : []),
            ]}
          />
          <p className="dash-note">
            <strong>IPG : {data.ipg.value !== null ? `${show(data.ipg.value, "/100", 0)}` : "non calculé"}</strong>
            {data.ipg.value !== null && <> · {data.ipg.status === "complete" ? "complet" : `partiel, couverture ${show(data.ipg.coverage, " %", 0)}`} · confiance {data.ipg.confidence_label?.toLowerCase()}</>}
            {data.ipg.value === null && <> — {data.ipg.message}</>}
          </p>
        </Panel>

        <Panel span={6} icon={Timer} title="Temps de jeu par match" subtitle="Minutes jouées et contributions (buts + passes décisives)" className="chart-card">
          <LineChart
            height={240}
            secondAxis
            categories={matchLabels}
            series={[
              { name: "Minutes", data: charts.matches.map((m) => m.minutes), type: "bar", color: "#0F172A" },
              { name: "Buts + passes D.", data: charts.matches.map((m) => m.goals + m.assists), yAxisIndex: 1, color: "#10B981" },
            ]}
            emptyLabel="Aucune minute enregistrée cette saison."
          />
        </Panel>
        <Panel span={6} icon={Trophy} title="Historique des matchs" subtitle="Derniers résultats de mon équipe" actions={<PanelLink to="/player/matchs">Tous</PanelLink>}>
          {data.last_results.length ? (
            <ul className="result-list dash-list">
              {data.last_results.map((m) => {
                const line = charts.matches.find((s) => s.match_id === m.id);
                return (
                  <li key={m.id}>
                    <ResultPill result={m.result} />
                    <Link to={`/player/matchs/${m.id}`} className="dash-row">
                      <span className="dash-row-copy">
                        <strong>{m.is_home ? "vs" : "@"} {m.opponent}</strong>
                        <small>
                          {formatDate(m.kickoff_at)}
                          {line ? ` · ${line.minutes} min · ${line.goals} but(s) · ${line.assists} PD` : " · non aligné"}
                        </small>
                      </span>
                    </Link>
                    <strong className="dash-row-value">{m.goals_for} - {m.goals_against}</strong>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="muted-note">Aucun match joué.</p>
          )}
        </Panel>

        <Panel span={6} icon={Gauge} title="Charge d’entraînement" subtitle="Charge hebdomadaire (sRPE, UA)" className="chart-card" actions={<PanelLink to="/player/entrainements">Séances</PanelLink>}>
          <BarChart
            height={230}
            categories={charts.weekly_load.map((w) => shortDay(w.week))}
            series={[{ name: "Charge (UA)", data: charts.weekly_load.map((w) => w.load || null) }]}
            emptyLabel="Aucune séance avec RPE sur les dernières semaines."
          />
        </Panel>
        <Panel
          span={6}
          icon={HeartPulse}
          title="Tendances du bien-être"
          subtitle="30 derniers jours (questionnaires)"
          className="chart-card"
          actions={
            <Segmented
              label="Indicateur de bien-être"
              value={wellnessView}
              onChange={setWellnessView}
              options={[{ value: "score", label: "Score" }, { value: "fatigue", label: "Fatigue" }, { value: "sleep", label: "Sommeil" }]}
            />
          }
        >
          <AreaChart
            height={230}
            categories={charts.wellness.map((w) => shortDay(w.date))}
            yMin={wellnessView === "score" ? 5 : wellnessView === "fatigue" ? 1 : undefined}
            yMax={wellnessView === "score" ? 25 : wellnessView === "fatigue" ? 5 : undefined}
            unit={wellnessView === "sleep" ? " h" : ""}
            series={[
              wellnessView === "score"
                ? { name: "Score bien-être (5-25)", data: charts.wellness.map((w) => w.score) }
                : wellnessView === "fatigue"
                  ? { name: "Fatigue (1-5)", data: charts.wellness.map((w) => w.fatigue), color: "#F59E0B" }
                  : { name: "Sommeil (h)", data: charts.wellness.map((w) => w.sleep_hours), color: "#3B82F6" },
            ]}
            emptyLabel="Complétez votre questionnaire quotidien pour suivre votre forme."
          />
        </Panel>

        <Panel span={4} icon={CalendarDays} title="Mon programme" subtitle="Prochaines échéances">
          <div className="next-up">
            {data.next_match ? (
              <Link to={`/player/matchs/${data.next_match.id}`} className="next-event next-match next-up-card">
                <span className="date-tile"><strong>{new Date(data.next_match.kickoff_at).getDate()}</strong><small>{new Date(data.next_match.kickoff_at).toLocaleDateString("fr-FR", { month: "short" })}</small></span>
                <span className="dash-row-copy">
                  <strong>{data.next_match.is_home ? "vs" : "@"} {data.next_match.opponent}</strong>
                  <small>{formatDateTime(data.next_match.kickoff_at)} · {data.next_match.competition ?? "Match amical"}</small>
                  {data.next_match.venue && <small><MapPin size={11} /> {data.next_match.venue}</small>}
                </span>
              </Link>
            ) : (
              <p className="muted-note">Aucun match programmé.</p>
            )}
            {data.next_training ? (
              <Link to="/player/entrainements" className="next-event next-up-card">
                <span className="date-tile is-training"><strong>{new Date(data.next_training.starts_at).getDate()}</strong><small>{new Date(data.next_training.starts_at).toLocaleDateString("fr-FR", { month: "short" })}</small></span>
                <span className="dash-row-copy">
                  <strong>{trainingTypeLabels[data.next_training.type]} · {data.next_training.duration_min} min</strong>
                  <small>{formatDateTime(data.next_training.starts_at)} · intensité {intensityLabels[data.next_training.intensity].toLowerCase()}</small>
                </span>
              </Link>
            ) : (
              <p className="muted-note">Aucune séance programmée.</p>
            )}
            <Link to="/player/bien-etre" className={`next-up-card wellness-shortcut${data.wellness_today ? " is-done" : ""}`}>
              <span className="quick-action-icon"><HeartPulse size={16} /></span>
              <span className="dash-row-copy">
                <strong>Questionnaire de bien-être</strong>
                <small>{data.wellness_today ? "Complété aujourd’hui — modifiable" : "À compléter aujourd’hui (1 min)"}</small>
              </span>
              <ChevronRight size={15} />
            </Link>
          </div>
        </Panel>
        <Panel span={4} icon={Target} title="Mes objectifs" subtitle="Progression calculée sur vos données" actions={<PanelLink to="/player/objectifs">Gérer</PanelLink>}>
          {goals.isLoading ? (
            <div className="skeleton" style={{ height: 150 }} />
          ) : activeGoals.length ? (
            <ul className="goal-mini-list">
              {activeGoals.map((goal) => (
                <li key={goal.id}>
                  <div>
                    <strong>{goal.title}</strong>
                    <em>{goal.progress === null ? "—" : `${Math.round(goal.progress)} %`}</em>
                  </div>
                  <Meter value={goal.progress} tone={goal.status === "achieved" ? "green" : (goal.progress ?? 0) >= 50 ? "blue" : "amber"} label={goal.title} />
                  <small>
                    {goalStatusLabels[goal.status]} · {show(goal.current_value)} / {show(goal.target_value)} {goal.unit}
                    {goal.status === "active" ? ` · ${goal.days_left} j restants` : ""}
                  </small>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted-note">Aucun objectif en cours. <Link className="panel-link" to="/player/objectifs">Créer un objectif</Link></p>
          )}
        </Panel>
        <Panel span={4} icon={Moon} title="Récupération" subtitle="Moyenne 7 j vs 7 j précédents" actions={<PanelLink to="/player/recuperation">Détail</PanelLink>}>
          {recovery.isLoading ? (
            <div className="skeleton" style={{ height: 150 }} />
          ) : (
            <ul className="recovery-mini">
              {RECOVERY_ITEMS.map((item) => {
                const t = trends[item.key];
                const d = t ? diff(t.recent, t.previous) : null;
                return (
                  <li key={item.key}>
                    <span>{item.label}</span>
                    <strong>{t?.recent === null || t?.recent === undefined ? "—" : `${show(t.recent)}${item.unit}`}</strong>
                    {d !== null && d !== 0 ? (
                      <em className={(item.invert ? d < 0 : d > 0) ? "is-better" : "is-worse"}>{d > 0 ? "+" : ""}{d.toLocaleString("fr-FR")}</em>
                    ) : (
                      <em className="is-flat">{d === 0 ? "stable" : "—"}</em>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          {kpis.acwr_zone && (
            <p className="dash-note"><Badge tone={acwrZoneTones[kpis.acwr_zone]}>{acwrZoneLabels[kpis.acwr_zone]}</Badge> Indicateurs descriptifs, non médicaux.</p>
          )}
        </Panel>

        <Panel span={4} icon={Lightbulb} title="Recommandations" subtitle="Basées sur des règles explicites" actions={<PanelLink to="/player/recommandations">Toutes</PanelLink>}>
          {data.recommendations.length ? (
            <ul className="reco-mini">
              {data.recommendations.map((r) => (
                <li key={r.id} className={`reco-${r.priority}`}>
                  {r.link ? <Link to={r.link}>{r.title}</Link> : <span>{r.title}</span>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted-note">Aucune recommandation pour le moment.</p>
          )}
        </Panel>
        <Panel span={4} icon={Activity} title="Notifications" subtitle={`${data.notifications.unread} non lue(s)`} actions={<PanelLink to="/player/notifications">Historique</PanelLink>}>
          {data.notifications.items.length ? (
            <ul className="activity-feed">
              {data.notifications.items.map((n) => (
                <li key={n.id} className={n.read_at ? "" : "is-unread"}>
                  <NotificationIcon kind={n.kind} />
                  <span><strong>{n.title}</strong><small>{relativeTime(n.created_at)}</small></span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted-note">Aucune notification.</p>
          )}
        </Panel>
        <Panel span={4} icon={Activity} title="Activité récente">
          {data.activities.length ? (
            <ul className="activity-feed">
              {data.activities.slice(0, 5).map((a, i) => (
                <li key={`${a.kind}-${i}`}>
                  <NotificationIcon kind={a.kind === "rpe" ? "training" : a.kind} />
                  <span>
                    {a.link ? <Link to={a.link}><strong>{a.title}</strong></Link> : <strong>{a.title}</strong>}
                    <small>{a.detail} · {relativeTime(a.date)}</small>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted-note">Aucune activité récente.</p>
          )}
        </Panel>
      </div>
    </div>
  );
}
