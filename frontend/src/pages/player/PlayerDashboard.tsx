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
  Shield,
  Swords,
  Target,
  Timer,
  Trophy,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Avatar } from "../../components/ui/Avatar";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { KpiCard } from "../../components/ui/KpiCard";
import { cartesian, radar, radarReady, shortDay, statLabels, statText } from "../../components/player/charts";
import { AvailabilityBadge, NotificationIcon, PlayerQuery, SectionCard, show } from "../../components/player/PlayerUI";
import { formatDateTime, formatWeekday, positionLabels, relativeTime, trainingTypeLabels, intensityLabels } from "../../lib/format";
import { acwrZoneLabels, acwrZoneTones, playerApi, type PlayerDashboard as Data } from "../../lib/playerApi";

const focusIcons: Record<string, typeof Activity> = {
  pass_accuracy: Footprints,
  duel_success: Swords,
  defensive_actions_per90: Shield,
  shot_accuracy: Crosshair,
  xg: Target,
};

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
  // Indicateurs adaptes au poste : uniquement ceux calcules par l'API pour le tableau de bord.
  const focus = data.focus.filter((key) => key in kpis && !["goals", "assists", "minutes", "matches"].includes(key)).slice(0, 2);
  const matchLabels = charts.matches.map((m) => `${shortDay(m.kickoff_at)} ${m.opponent.replace(/\s*\(fictif\)/, "")}`);

  return (
    <>
      <section className="player-hero-card">
        <div className="player-hero-main">
          <div className="player-hero-avatar">
            <Avatar name={name} src={profile.photo} size="xl" />
            {profile.jersey_number !== null && <span className="player-hero-jersey">{profile.jersey_number}</span>}
          </div>
          <div className="player-hero-copy">
            <span className="player-hero-greeting">{greeting()}, {profile.first_name} 👋</span>
            <h1>{name} {profile.is_demo && <DemoBadge />}</h1>
            <div className="player-hero-meta">
              <span><Shield size={14} /> {profile.team_name ?? "Sans équipe"}</span>
              <span><Activity size={14} /> {positionLabels[profile.primary_position]} · {profile.position_group}</span>
              {data.season && <span><CalendarDays size={14} /> Saison {data.season}</span>}
            </div>
            <div className="player-hero-badges">
              <AvailabilityBadge availability={profile.availability} />
              {data.wellness_today ? <Badge tone="green">Questionnaire du jour complété</Badge> : <Badge tone="amber">Questionnaire du jour à compléter</Badge>}
            </div>
          </div>
        </div>
        {!data.wellness_today && (
          <Link to="/player/bien-etre" className="player-hero-cta">
            <HeartPulse size={18} />
            <span><strong>Comment vous sentez-vous ?</strong><small>Répondez au questionnaire de bien-être (1 min)</small></span>
            <ChevronRight size={18} />
          </Link>
        )}
      </section>

      <div className="kpi-grid player-kpis">
        <KpiCard label="Matchs joués" value={kpis.matches} icon={CalendarCheck} tone="green" footnote={`${kpis.starts} titularisation${kpis.starts > 1 ? "s" : ""}`} />
        <KpiCard label="Minutes jouées" value={kpis.minutes.toLocaleString("fr-FR")} icon={Clock} tone="blue" footnote="Saison en cours" />
        <KpiCard label="Buts · Passes D." value={`${kpis.goals} · ${kpis.assists}`} icon={Goal} tone="violet" footnote={kpis.xg !== null ? `xG cumulé ${show(kpis.xg, "", 2)}` : "xG non renseigné"} />
        <KpiCard label="Entraînements" value={kpis.trainings_completed} icon={Dumbbell} tone="slate" footnote={`Présence ${show(kpis.training_attendance_rate, " %")}`} />
        <KpiCard
          label="Charge aiguë (7 j)"
          value={show(kpis.acute_load, " UA", 0)}
          icon={Gauge}
          tone={kpis.acwr_zone === "high" ? "red" : kpis.acwr_zone === "watch" ? "amber" : "green"}
          footnote={kpis.acwr !== null && kpis.acwr_zone ? `ACWR ${show(kpis.acwr, "", 2)} · ${acwrZoneLabels[kpis.acwr_zone]}` : "ACWR : données insuffisantes"}
        />
        <KpiCard
          label="Fatigue déclarée"
          value={kpis.fatigue !== null ? `${kpis.fatigue}/5` : "—"}
          icon={BatteryMedium}
          tone={kpis.fatigue !== null && kpis.fatigue >= 4 ? "red" : "amber"}
          footnote={kpis.fatigue_date ? `Réponse du ${formatWeekday(kpis.fatigue_date)}` : "Aucun questionnaire"}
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

      <div className="player-dash-grid">
        <div className="player-dash-main">
          <div className="chart-grid">
            <SectionCard title="Évolution de mes performances" icon={<Activity size={16} />} subtitle="Précision des passes et duels gagnés par match (%)" className="chart-card">
              {charts.matches.length ? (
                <Chart
                  height={250}
                  option={cartesian(matchLabels, [
                    { name: "Passes réussies", data: charts.matches.map((m) => m.derived.pass_accuracy), area: true },
                    { name: "Duels gagnés", data: charts.matches.map((m) => m.derived.duel_success) },
                  ], { yMax: 100, unit: "%" })}
                />
              ) : <EmptyState compact title="Aucun match joué" description="Vos courbes apparaîtront après votre premier match." />}
            </SectionCard>
            <SectionCard title="Temps de jeu par match" icon={<Timer size={16} />} subtitle="Minutes jouées et contributions" className="chart-card">
              {charts.matches.length ? (
                <Chart
                  height={250}
                  option={cartesian(matchLabels, [
                    { name: "Minutes", data: charts.matches.map((m) => m.minutes), type: "bar", color: "#0F172A" },
                    { name: "Buts + passes D.", data: charts.matches.map((m) => m.goals + m.assists), yAxisIndex: 1, color: "#10B981" },
                  ], { secondAxis: true })}
                />
              ) : <EmptyState compact title="Aucun match joué" description="Aucune minute enregistrée cette saison." />}
            </SectionCard>
            <SectionCard title="Charge d’entraînement" icon={<Gauge size={16} />} subtitle="Charge hebdomadaire (sRPE, UA)" className="chart-card">
              {charts.weekly_load.some((w) => w.load > 0) ? (
                <Chart height={250} option={cartesian(charts.weekly_load.map((w) => shortDay(w.week)), [{ name: "Charge (UA)", data: charts.weekly_load.map((w) => w.load), type: "bar" }])} />
              ) : <EmptyState compact title="Pas de charge mesurée" description="Aucune séance avec RPE sur les dernières semaines." />}
            </SectionCard>
            <SectionCard title="Fatigue et bien-être" icon={<HeartPulse size={16} />} subtitle="30 derniers jours (questionnaires)" className="chart-card">
              {charts.wellness.length ? (
                <Chart
                  height={250}
                  option={cartesian(charts.wellness.map((w) => shortDay(w.date)), [
                    { name: "Score bien-être (5-25)", data: charts.wellness.map((w) => w.score), area: true },
                    { name: "Fatigue (1-5)", data: charts.wellness.map((w) => w.fatigue), yAxisIndex: 1, color: "#F59E0B" },
                  ], { secondAxis: true, yMin: 5, yMax: 25 })}
                />
              ) : <EmptyState compact title="Aucun questionnaire" description="Complétez votre questionnaire quotidien pour suivre votre forme." />}
            </SectionCard>
          </div>
          <SectionCard
            title="Mes dimensions de performance"
            icon={<Trophy size={16} />}
            subtitle="Scores 0-100 calculés par règles explicites (45 derniers jours vs 45 précédents)"
            actions={<Link className="panel-link" to="/player/performances">Détails <ChevronRight size={14} /></Link>}
            className="chart-card"
          >
            {radarReady(charts.dimensions) ? (
              <Chart height={300} option={radar(charts.dimensions)} />
            ) : <EmptyState compact title="Données insuffisantes" description="Au moins trois dimensions notées sont nécessaires pour afficher le radar." />}
            <p className="muted-note">{data.ipg.message}</p>
          </SectionCard>
        </div>

        <aside className="player-dash-side">
          <SectionCard title="Prochain match" icon={<CalendarDays size={16} />}>
            {data.next_match ? (
              <Link to={`/player/matchs/${data.next_match.id}`} className="next-event next-match">
                <span className="next-event-date">{formatDateTime(data.next_match.kickoff_at)}</span>
                <strong>{data.next_match.is_home ? "vs" : "@"} {data.next_match.opponent}</strong>
                <small>{data.next_match.competition ?? "Match amical"}</small>
                {data.next_match.venue && <small><MapPin size={12} /> {data.next_match.venue}</small>}
              </Link>
            ) : <p className="muted-note">Aucun match programmé.</p>}
          </SectionCard>
          <SectionCard title="Prochain entraînement" icon={<Dumbbell size={16} />}>
            {data.next_training ? (
              <Link to="/player/entrainements" className="next-event">
                <span className="next-event-date">{formatDateTime(data.next_training.starts_at)}</span>
                <strong>{trainingTypeLabels[data.next_training.type]} · {data.next_training.duration_min} min</strong>
                <small>Intensité {intensityLabels[data.next_training.intensity].toLowerCase()}{data.next_training.objective ? ` · ${data.next_training.objective}` : ""}</small>
              </Link>
            ) : <p className="muted-note">Aucune séance programmée.</p>}
          </SectionCard>
          <SectionCard title="Derniers résultats" icon={<Trophy size={16} />} actions={<Link className="panel-link" to="/player/matchs">Tous</Link>}>
            {data.last_results.length ? (
              <ul className="result-list">
                {data.last_results.map((m) => (
                  <li key={m.id}>
                    <ResultPill result={m.result} />
                    <Link to={`/player/matchs/${m.id}`}>{m.is_home ? "vs" : "@"} {m.opponent}</Link>
                    <strong>{m.goals_for} - {m.goals_against}</strong>
                  </li>
                ))}
              </ul>
            ) : <p className="muted-note">Aucun match joué.</p>}
          </SectionCard>
          <SectionCard title="Recommandations" icon={<Lightbulb size={16} />} actions={<Link className="panel-link" to="/player/recommandations">Toutes</Link>}>
            {data.recommendations.length ? (
              <ul className="reco-mini">
                {data.recommendations.map((r) => (
                  <li key={r.id} className={`reco-${r.priority}`}>
                    {r.link ? <Link to={r.link}>{r.title}</Link> : <span>{r.title}</span>}
                  </li>
                ))}
              </ul>
            ) : <p className="muted-note">Aucune recommandation pour le moment.</p>}
          </SectionCard>
          <SectionCard title="Notifications" icon={<NotificationIcon kind="all" />} subtitle={`${data.notifications.unread} non lue(s)`} actions={<Link className="panel-link" to="/player/notifications">Historique</Link>}>
            {data.notifications.items.length ? (
              <ul className="activity-feed">
                {data.notifications.items.map((n) => (
                  <li key={n.id} className={n.read_at ? "" : "is-unread"}>
                    <NotificationIcon kind={n.kind} />
                    <span><strong>{n.title}</strong><small>{relativeTime(n.created_at)}</small></span>
                  </li>
                ))}
              </ul>
            ) : <p className="muted-note">Aucune notification.</p>}
          </SectionCard>
          <SectionCard title="Activité récente" icon={<Activity size={16} />}>
            {data.activities.length ? (
              <ul className="activity-feed">
                {data.activities.map((a, i) => (
                  <li key={`${a.kind}-${i}`}>
                    <NotificationIcon kind={a.kind === "rpe" ? "training" : a.kind} />
                    <span>
                      {a.link ? <Link to={a.link}><strong>{a.title}</strong></Link> : <strong>{a.title}</strong>}
                      <small>{a.detail} · {relativeTime(a.date)}</small>
                    </span>
                  </li>
                ))}
              </ul>
            ) : <p className="muted-note">Aucune activité récente.</p>}
          </SectionCard>
          {kpis.acwr_zone && (
            <p className="muted-note"><Badge tone={acwrZoneTones[kpis.acwr_zone]}>{acwrZoneLabels[kpis.acwr_zone]}</Badge> Indicateur de charge descriptif, non médical.</p>
          )}
        </aside>
      </div>
    </>
  );
}
