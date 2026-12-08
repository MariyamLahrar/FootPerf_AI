import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Pencil, RotateCcw, Save, Trash2, UserPlus } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage } from "../../lib/api";
import { formatDateTime, formatNumber, formatPercent, matchStatusLabels, positionLabels, resultLabels } from "../../lib/format";
import { STAT_KEYS, type PlayerStatInput, type StatKey } from "../../types";
import { MatchFormModal, matchStatusTones } from "./MatchesPage";

const STAT_COLUMNS: { key: StatKey | "xg" | "xa"; label: string; title: string; step?: number }[] = [
  { key: "minutes", label: "Min", title: "Minutes jouées" },
  { key: "goals", label: "B", title: "Buts" },
  { key: "assists", label: "PD", title: "Passes décisives" },
  { key: "shots", label: "Tirs", title: "Tirs" },
  { key: "shots_on_target", label: "Cadr.", title: "Tirs cadrés" },
  { key: "passes_attempted", label: "P.tent", title: "Passes tentées" },
  { key: "passes_completed", label: "P.réus", title: "Passes réussies" },
  { key: "dribbles_attempted", label: "Drb", title: "Dribbles tentés" },
  { key: "dribbles_completed", label: "Drb✓", title: "Dribbles réussis" },
  { key: "duels", label: "Duels", title: "Duels disputés" },
  { key: "duels_won", label: "D.gag", title: "Duels gagnés" },
  { key: "tackles", label: "Tac", title: "Tacles" },
  { key: "interceptions", label: "Int", title: "Interceptions" },
  { key: "fouls", label: "F", title: "Fautes" },
  { key: "yellow_cards", label: "CJ", title: "Cartons jaunes" },
  { key: "red_cards", label: "CR", title: "Cartons rouges" },
  { key: "xg", label: "xG", title: "Expected goals (si disponible)", step: 0.01 },
  { key: "xa", label: "xA", title: "Expected assists (si disponible)", step: 0.01 },
];

function emptyRow(playerId: string): PlayerStatInput {
  const base = Object.fromEntries(STAT_KEYS.map((key) => [key, 0])) as Record<StatKey, number>;
  return { player_id: playerId, is_starter: false, position: null, xg: null, xa: null, ...base };
}

export function MatchDetailPage() {
  const { id = "" } = useParams();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [rows, setRows] = useState<PlayerStatInput[]>([]);
  const [dirty, setDirty] = useState(false);
  const query = useQuery({ queryKey: ["match", id], queryFn: () => adminApi.match(id) });
  const match = query.data;
  const roster = useQuery({
    queryKey: ["players", "roster", match?.team_id],
    queryFn: () => adminApi.players({ team_id: match!.team_id, page_size: 200 }),
    enabled: Boolean(match?.team_id),
  });

  useEffect(() => {
    if (match) {
      setRows(match.stats.map(({ player_name: _name, jersey_number: _number, primary_position: _position, derived: _derived, ...row }) => row));
      setDirty(false);
    }
  }, [match]);

  const players = useMemo(() => new Map((roster.data?.items ?? []).map((p) => [p.id, p])), [roster.data]);
  const derived = useMemo(() => new Map((match?.stats ?? []).map((s) => [s.player_id, s.derived])), [match]);
  const available = (roster.data?.items ?? []).filter((p) => !rows.some((r) => r.player_id === p.id));
  const played = match?.status === "played";

  const save = useMutation({
    mutationFn: () => adminApi.saveMatchStats(id, rows),
    onSuccess: (detail) => {
      queryClient.setQueryData(["match", id], detail);
      void queryClient.invalidateQueries({ queryKey: ["matches"] });
      void queryClient.invalidateQueries({ queryKey: ["player"] });
      toast.success("Composition et statistiques enregistrées.");
    },
    onError: (error) => toast.error(apiErrorMessage(error)),
  });

  function update(index: number, patch: Partial<PlayerStatInput>) {
    setRows((current) => current.map((row, i) => (i === index ? { ...row, ...patch } : row)));
    setDirty(true);
  }

  const starters = rows.filter((r) => r.is_starter).length;

  return (
    <div className="module-page">
      <Link to="/admin/matchs" className="back-link"><ArrowLeft size={15} /> Tous les matchs</Link>
      <QueryState isLoading={query.isLoading} error={query.error} label="Chargement du match">
        {match && (
          <>
            <section className="panel-card match-hero">
              <div className="match-hero-team">
                <span className="field-label">{match.is_home ? "Domicile" : "Extérieur"}</span>
                <strong>{match.team_name}</strong>
              </div>
              <div className="match-hero-score">
                <span>{match.goals_for ?? "–"}</span>
                <i>:</i>
                <span>{match.goals_against ?? "–"}</span>
                {match.result && <small className={`result-text result-${match.result}`}>{resultLabels[match.result]}</small>}
              </div>
              <div className="match-hero-team right">
                <span className="field-label">Adversaire</span>
                <strong>{match.opponent}</strong>
              </div>
              <div className="match-hero-meta">
                <Badge tone={matchStatusTones[match.status]} dot>{matchStatusLabels[match.status]}</Badge>
                {match.is_demo && <DemoBadge />}
                {match.archived_at && <Badge tone="slate">Archivé</Badge>}
                <span>{formatDateTime(match.kickoff_at)}</span>
                <span>{match.competition ?? "Compétition non renseignée"} · {match.season}</span>
                {match.venue && <span>{match.venue}</span>}
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditing(true)}><Pencil size={14} /> Modifier</button>
              </div>
            </section>

            {played && match.stats.length > 0 && (
              <div className="stat-strip">
                <div><small>Tirs (cadrés)</small><strong>{match.totals.shots} ({match.totals.shots_on_target})</strong></div>
                <div><small>Précision des passes</small><strong>{formatPercent(match.totals.pass_accuracy)}</strong></div>
                <div><small>Duels gagnés</small><strong>{formatPercent(match.totals.duel_success)}</strong></div>
                <div><small>Dribbles réussis</small><strong>{formatPercent(match.totals.dribble_success)}</strong></div>
                <div><small>Tacles + interceptions</small><strong>{(match.totals.tackles ?? 0) + (match.totals.interceptions ?? 0)}</strong></div>
                <div><small>xG équipe</small><strong>{formatNumber(match.totals.xg, 2)}</strong></div>
              </div>
            )}

            <section className="panel-card table-card">
              <div className="table-toolbar">
                <div>
                  <h3>Composition {played ? "et statistiques individuelles" : "prévue"}</h3>
                  <p>{rows.length} joueur(s) · {starters}/11 titulaires{!played && " · les statistiques se saisissent une fois le match joué"}</p>
                </div>
                <div className="toolbar-actions">
                  <select
                    className="input input-sm"
                    value=""
                    aria-label="Ajouter un joueur"
                    disabled={available.length === 0}
                    onChange={(e) => {
                      if (!e.target.value) return;
                      setRows((current) => [...current, emptyRow(e.target.value)]);
                      setDirty(true);
                    }}
                  >
                    <option value="">{available.length ? "+ Ajouter un joueur" : "Effectif complet"}</option>
                    {available.map((p) => <option key={p.id} value={p.id}>{p.jersey_number ? `${p.jersey_number}. ` : ""}{p.first_name} {p.last_name}{p.availability.status === "unavailable" ? " (indisponible)" : ""}</option>)}
                  </select>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    disabled={available.length === 0}
                    onClick={() => {
                      setRows((current) => [...current, ...available.filter((p) => p.availability.status === "available").map((p) => emptyRow(p.id))]);
                      setDirty(true);
                    }}
                  >
                    <UserPlus size={14} /> Ajouter les disponibles
                  </button>
                  {dirty && (
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => { void query.refetch(); }}>
                      <RotateCcw size={14} /> Annuler
                    </button>
                  )}
                  <button type="button" className="btn btn-primary btn-sm" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>
                    {save.isPending ? <span className="button-spinner" /> : <Save size={14} />} Enregistrer
                  </button>
                </div>
              </div>

              {rows.length === 0 ? (
                <EmptyState title="Aucun joueur dans la composition" description="Ajoutez les joueurs de l’effectif ayant participé ou convoqués pour ce match." />
              ) : (
                <div className="table-scroll">
                  <table className="data-table stats-table">
                    <thead>
                      <tr>
                        <th>Joueur</th>
                        <th title="Titulaire">Tit.</th>
                        {STAT_COLUMNS.map((column) => <th key={column.key} title={column.title}>{column.label}</th>)}
                        <th title="Précision des passes (calculée)">%P</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((row, index) => {
                        const player = players.get(row.player_id);
                        const stat = match.stats.find((s) => s.player_id === row.player_id);
                        const name = player ? `${player.first_name} ${player.last_name}` : stat?.player_name ?? "Joueur";
                        return (
                          <tr key={row.player_id}>
                            <td className="sticky-col">
                              <strong>{player?.jersey_number ?? stat?.jersey_number ?? ""} {name}</strong>
                              <small className="cell-sub">{positionLabels[player?.primary_position ?? stat?.primary_position ?? "CM"]}</small>
                            </td>
                            <td><input type="checkbox" aria-label={`${name} titulaire`} checked={row.is_starter} onChange={(e) => update(index, { is_starter: e.target.checked })} /></td>
                            {STAT_COLUMNS.map((column) => (
                              <td key={column.key}>
                                <input
                                  className="stat-input"
                                  type="number"
                                  min={0}
                                  step={column.step ?? 1}
                                  aria-label={`${column.title} — ${name}`}
                                  disabled={!played}
                                  value={row[column.key] ?? ""}
                                  onChange={(e) => {
                                    const raw = e.target.value;
                                    const value = column.step ? (raw === "" ? null : Number(raw)) : raw === "" ? 0 : Math.max(0, Math.round(Number(raw)));
                                    update(index, { [column.key]: value } as Partial<PlayerStatInput>);
                                  }}
                                />
                              </td>
                            ))}
                            <td className="number-cell muted-cell">{dirty ? "…" : formatPercent(derived.get(row.player_id)?.pass_accuracy)}</td>
                            <td>
                              <button type="button" className="icon-button danger" aria-label={`Retirer ${name}`} onClick={() => { setRows((current) => current.filter((_, i) => i !== index)); setDirty(true); }}>
                                <Trash2 size={15} />
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
              <p className="field-hint table-footnote">
                Contrôles automatiques : tirs cadrés ≤ tirs, passes réussies ≤ tentées, duels gagnés ≤ disputés, total des buts ≤ score de l’équipe.
                Les indicateurs dérivés (%, par 90 min) sont recalculés après enregistrement. <ResultPill result={match.result} />
              </p>
            </section>

            {editing && (
              <MatchFormModal
                match={match}
                onClose={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  void queryClient.invalidateQueries({ queryKey: ["match", id] });
                  void queryClient.invalidateQueries({ queryKey: ["matches"] });
                  toast.success("Match mis à jour.");
                }}
              />
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}
