import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, MapPin, Trophy, UserRound, UsersRound } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { statLabels, statText } from "../../components/player/charts";
import { PlayerQuery, ProgressBar, SectionCard } from "../../components/player/PlayerUI";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { formatDateTime, matchStatusLabels, positionLabels } from "../../lib/format";
import { playerApi, type PlayerMatchDetail } from "../../lib/playerApi";

const MY_KEYS = ["goals", "assists", "shots", "shots_on_target", "xg", "xa", "tackles", "interceptions", "fouls"] as const;
const SHARE_KEYS: { key: string; label: string }[] = [
  { key: "shots", label: "Tirs" },
  { key: "passes_attempted", label: "Passes tentées" },
  { key: "duels", label: "Duels disputés" },
  { key: "tackles", label: "Tacles" },
  { key: "interceptions", label: "Interceptions" },
];

export function PlayerMatchDetailPage() {
  const { id = "" } = useParams();
  const query = useQuery({ queryKey: ["player", "match", id], queryFn: () => playerApi.match(id), retry: false });
  return (
    <div className="module-page player-page">
      <Link to="/player/matchs" className="back-link"><ArrowLeft size={15} /> Mes matchs</Link>
      <PlayerQuery isLoading={query.isLoading} error={query.error}>
        {query.data && <MatchContent match={query.data} />}
      </PlayerQuery>
    </div>
  );
}

function MatchContent({ match }: { match: PlayerMatchDetail }) {
  const me = match.my_stats;
  const team = match.team_totals;
  return (
    <>
      <section className="panel-card match-hero player-match-hero">
        <div className="match-hero-team">
          <span className="field-label">{match.is_home ? "Domicile" : "Extérieur"}</span>
          <strong>{match.team_name}</strong>
        </div>
        <div className="match-hero-score">
          <span>{match.goals_for ?? "–"}</span>
          <i>:</i>
          <span>{match.goals_against ?? "–"}</span>
        </div>
        <div className="match-hero-team right">
          <span className="field-label">Adversaire</span>
          <strong>{match.opponent}</strong>
        </div>
        <div className="match-hero-meta">
          <Badge tone={match.status === "played" ? "green" : "blue"} dot>{matchStatusLabels[match.status]}</Badge>
          <ResultPill result={match.result} />
          {match.is_demo && <DemoBadge />}
          <span><CalendarDays size={13} /> {formatDateTime(match.kickoff_at)}</span>
          <span><Trophy size={13} /> {match.competition ?? "Amical"} · {match.season}</span>
          {match.venue && <span><MapPin size={13} /> {match.venue}</span>}
        </div>
      </section>

      {match.status !== "played" ? (
        <section className="panel-card"><EmptyState title="Match à venir" description="Vos statistiques apparaîtront une fois le match joué et saisi par le staff." /></section>
      ) : !me ? (
        <section className="panel-card"><EmptyState title="Vous n’avez pas participé à ce match" description="Seules les informations collectives de l’équipe sont disponibles." /></section>
      ) : (
        <div className="chart-grid">
          <SectionCard title="Ma performance" icon={<UserRound size={16} />} subtitle={`${me.position ? positionLabels[me.position] : "Poste non renseigné"} · ${me.is_starter ? "titulaire" : "remplaçant"} · ${me.minutes} minutes`}>
            <div className="mini-stat-grid">
              {MY_KEYS.map((key) => (
                <div key={key} className="mini-stat">
                  <strong>{statText(key, me[key])}</strong>
                  <span>{statLabels[key].label}</span>
                </div>
              ))}
              <div className="mini-stat"><strong>{me.yellow_cards + me.red_cards}</strong><span>Cartons</span></div>
            </div>
            <div className="ratio-list">
              {([
                ["Précision des passes", me.derived.pass_accuracy, `${me.passes_completed}/${me.passes_attempted}`],
                ["Duels gagnés", me.derived.duel_success, `${me.duels_won}/${me.duels}`],
                ["Dribbles réussis", me.derived.dribble_success, `${me.dribbles_completed}/${me.dribbles_attempted}`],
                ["Tirs cadrés", me.derived.shot_accuracy, `${me.shots_on_target}/${me.shots}`],
              ] as const).map(([label, value, detail]) => (
                <div key={label} className="ratio-row">
                  <span>{label}<small>{detail}</small></span>
                  <ProgressBar value={value} label={label} />
                  <strong>{value === null ? "—" : `${value} %`}</strong>
                </div>
              ))}
            </div>
          </SectionCard>
          <SectionCard title="Données collectives de l’équipe" icon={<UsersRound size={16} />} subtitle={team ? `${team.players_used} joueurs utilisés · aucune donnée individuelle d’autres joueurs` : undefined}>
            {team ? (
              <>
                <div className="mini-stat-grid">
                  <div className="mini-stat"><strong>{statText("pass_accuracy", team.pass_accuracy)}</strong><span>Passes réussies (équipe)</span></div>
                  <div className="mini-stat"><strong>{statText("duel_success", team.duel_success)}</strong><span>Duels gagnés (équipe)</span></div>
                  <div className="mini-stat"><strong>{statText("xg", team.xg)}</strong><span>xG équipe</span></div>
                  <div className="mini-stat"><strong>{team.shots_on_target ?? "—"}/{team.shots ?? "—"}</strong><span>Tirs cadrés</span></div>
                </div>
                <h4 className="sub-heading">Ma part dans le volume de l’équipe</h4>
                <div className="ratio-list">
                  {SHARE_KEYS.map(({ key, label }) => {
                    const total = team[key];
                    const mine = me[key as keyof typeof me] as number;
                    const share = total ? Math.round((mine / total) * 1000) / 10 : null;
                    return (
                      <div key={key} className="ratio-row">
                        <span>{label}<small>{mine}/{total ?? "—"}</small></span>
                        <ProgressBar value={share} tone="navy" label={label} />
                        <strong>{share === null ? "—" : `${share} %`}</strong>
                      </div>
                    );
                  })}
                </div>
              </>
            ) : <EmptyState compact title="Aucune donnée collective" description="Les statistiques de l’équipe n’ont pas été saisies." />}
          </SectionCard>
        </div>
      )}
    </>
  );
}
