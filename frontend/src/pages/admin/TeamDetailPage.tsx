import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, Download, Dumbbell, Pencil, Shield, Trophy, UserPlus, UsersRound } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { Avatar } from "../../components/ui/Avatar";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { KpiCard } from "../../components/ui/KpiCard";
import { Modal } from "../../components/ui/Modal";
import { QueryState } from "../../components/ui/QueryState";
import { Tabs } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, downloadFile } from "../../lib/api";
import {
  absenceLabels,
  formatDate,
  formatDateTime,
  intensityLabels,
  matchStatusLabels,
  positionLabels,
  staffProfileLabels,
  trainingStatusLabels,
  trainingTypeLabels,
} from "../../lib/format";
import { TeamFormModal } from "./TeamsPage";

type TabValue = "players" | "staff" | "matches" | "trainings";

export function TeamDetailPage() {
  const { id = "" } = useParams();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<TabValue>("players");
  const [editing, setEditing] = useState(false);
  const [assigning, setAssigning] = useState<"players" | "staff" | null>(null);
  const query = useQuery({ queryKey: ["team", id], queryFn: () => adminApi.team(id) });
  const data = query.data;

  async function downloadReport() {
    try {
      await downloadFile(`/reports/teams/${id}.pdf`);
      toast.success("Rapport PDF téléchargé.");
    } catch (error) {
      toast.error(apiErrorMessage(error));
    }
  }

  return (
    <div className="module-page">
      <Link to="/admin/equipes" className="back-link"><ArrowLeft size={15} /> Toutes les équipes</Link>
      <QueryState isLoading={query.isLoading} error={query.error} label="Chargement de la fiche équipe">
        {data && (
          <>
            <section className="panel-card detail-hero">
              <Avatar name={data.team.name} src={data.team.logo} size="xl" square />
              <div className="detail-hero-copy">
                <div className="detail-hero-title">
                  <h1>{data.team.name}</h1>
                  {data.team.is_demo && <DemoBadge />}
                  <Badge tone={data.team.status === "active" ? "green" : "slate"} dot>{data.team.status === "active" ? "Active" : "Archivée"}</Badge>
                </div>
                <p>{data.team.category} · Saison {data.team.season} · <Trophy size={13} /> {data.team.competition ?? "Compétition non renseignée"}</p>
                {data.team.description && <p className="detail-hero-description">{data.team.description}</p>}
              </div>
              <div className="detail-hero-actions">
                <button type="button" className="btn btn-ghost" onClick={() => void downloadReport()}><Download size={16} /> Rapport PDF</button>
                <button type="button" className="btn btn-primary" onClick={() => setEditing(true)}><Pencil size={16} /> Modifier</button>
              </div>
            </section>

            <div className="kpi-grid kpi-grid-5">
              <KpiCard label="Effectif" value={data.players.length} icon={UsersRound} tone="green" footnote={`${data.players.filter((p) => p.availability.status === "available").length} disponibles`} />
              <KpiCard label="Staff affecté" value={data.staff.length} icon={Shield} tone="violet" />
              <KpiCard label="Matchs joués" value={data.record.played} icon={CalendarDays} tone="blue" footnote={`${data.matches.length} au total`} />
              <KpiCard label="Bilan V-N-D" value={`${data.record.wins}-${data.record.draws}-${data.record.losses}`} icon={Trophy} tone="amber" footnote={`${data.record.goals_for} buts pour, ${data.record.goals_against} contre`} />
              <KpiCard label="Entraînements" value={data.trainings.length} icon={Dumbbell} tone="slate" />
            </div>

            <section className="panel-card table-card">
              <div className="table-toolbar">
                <Tabs<TabValue>
                  value={tab}
                  onChange={setTab}
                  tabs={[
                    { value: "players", label: "Effectif", count: data.players.length },
                    { value: "staff", label: "Staff", count: data.staff.length },
                    { value: "matches", label: "Matchs", count: data.matches.length },
                    { value: "trainings", label: "Entraînements", count: data.trainings.length },
                  ]}
                />
                {(tab === "players" || tab === "staff") && (
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => setAssigning(tab)}>
                    <UserPlus size={15} /> {tab === "players" ? "Gérer l’effectif" : "Gérer le staff"}
                  </button>
                )}
              </div>

              {tab === "players" && (data.players.length === 0 ? (
                <EmptyState title="Aucun joueur affecté" description="Utilisez « Gérer l’effectif » pour ajouter des joueurs à cette équipe." />
              ) : (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead><tr><th>N°</th><th>Joueur</th><th>Poste</th><th>Âge</th><th>Disponibilité</th></tr></thead>
                    <tbody>
                      {data.players.map((player) => (
                        <tr key={player.id}>
                          <td className="number-cell">{player.jersey_number ?? "—"}</td>
                          <td>
                            <Link to={`/admin/joueurs/${player.id}`} className="user-cell link-cell">
                              <Avatar name={`${player.first_name} ${player.last_name}`} src={player.photo} size="sm" />
                              <strong>{player.first_name} {player.last_name}</strong>
                            </Link>
                          </td>
                          <td>{positionLabels[player.primary_position]}</td>
                          <td className="muted-cell">{player.age ?? "—"}</td>
                          <td>
                            {player.availability.status === "available" ? (
                              <Badge tone="green" dot>Disponible</Badge>
                            ) : (
                              <Badge tone="red" dot>{absenceLabels[player.availability.reason!]}</Badge>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}

              {tab === "staff" && (data.staff.length === 0 ? (
                <EmptyState title="Aucun membre du staff" description="Affectez des membres du staff à cette équipe." />
              ) : (
                <div className="mini-card-grid">
                  {data.staff.map((member) => (
                    <div key={member.id} className="mini-card">
                      <Avatar name={`${member.first_name} ${member.last_name}`} />
                      <div>
                        <strong>{member.first_name} {member.last_name}</strong>
                        <small>{staffProfileLabels[member.profile]}</small>
                      </div>
                    </div>
                  ))}
                </div>
              ))}

              {tab === "matches" && (data.matches.length === 0 ? (
                <EmptyState title="Aucun match" description="Les matchs de cette équipe apparaîtront ici." />
              ) : (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead><tr><th>Date</th><th>Adversaire</th><th>Lieu</th><th>Statut</th><th>Score</th><th>Résultat</th></tr></thead>
                    <tbody>
                      {data.matches.map((match) => (
                        <tr key={match.id}>
                          <td className="muted-cell">{formatDateTime(match.kickoff_at)}</td>
                          <td><Link className="link-cell" to={`/admin/matchs/${match.id}`}><strong>{match.opponent}</strong></Link></td>
                          <td>{match.is_home ? "Domicile" : "Extérieur"}</td>
                          <td>{matchStatusLabels[match.status]}</td>
                          <td className="number-cell">{match.goals_for !== null ? `${match.goals_for} - ${match.goals_against}` : "—"}</td>
                          <td><ResultPill result={match.result} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}

              {tab === "trainings" && (data.trainings.length === 0 ? (
                <EmptyState title="Aucun entraînement" description="Les séances de cette équipe apparaîtront ici." />
              ) : (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead><tr><th>Date</th><th>Type</th><th>Intensité</th><th>Durée</th><th>Présents</th><th>Statut</th></tr></thead>
                    <tbody>
                      {data.trainings.map((session) => (
                        <tr key={session.id}>
                          <td><Link className="link-cell" to={`/admin/entrainements/${session.id}`}><strong>{formatDate(session.starts_at)}</strong></Link></td>
                          <td>{trainingTypeLabels[session.type]}</td>
                          <td>{intensityLabels[session.intensity]}</td>
                          <td>{session.duration_min} min</td>
                          <td className="number-cell">{session.participants ? `${session.present}/${session.participants}` : "—"}</td>
                          <td>{trainingStatusLabels[session.status]}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </section>

            {editing && (
              <TeamFormModal
                team={data.team}
                onClose={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  void queryClient.invalidateQueries({ queryKey: ["team", id] });
                  void queryClient.invalidateQueries({ queryKey: ["teams"] });
                  toast.success("Équipe mise à jour.");
                }}
              />
            )}
            {assigning && (
              <AssignModal
                teamId={id}
                kind={assigning}
                selected={assigning === "players" ? data.players.map((p) => p.id) : data.staff.map((s) => s.id)}
                onClose={() => setAssigning(null)}
                onSaved={(count) => {
                  setAssigning(null);
                  void queryClient.invalidateQueries({ queryKey: ["team", id] });
                  void queryClient.invalidateQueries({ queryKey: ["teams"] });
                  void queryClient.invalidateQueries({ queryKey: ["players"] });
                  void queryClient.invalidateQueries({ queryKey: ["staff"] });
                  toast.success(`${count} ${assigning === "players" ? "joueur(s)" : "membre(s) du staff"} affecté(s).`);
                }}
              />
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}

function AssignModal({
  teamId,
  kind,
  selected,
  onClose,
  onSaved,
}: {
  teamId: string;
  kind: "players" | "staff";
  selected: string[];
  onClose: () => void;
  onSaved: (count: number) => void;
}) {
  const [ids, setIds] = useState<Set<string>>(new Set(selected));
  const [filter, setFilter] = useState("");
  const candidates = useQuery({
    queryKey: ["assign-candidates", kind],
    queryFn: async () => {
      if (kind === "players") {
        const page = await adminApi.players({ status: "active", page_size: 200 });
        return page.items.map((p) => ({
          id: p.id,
          name: `${p.first_name} ${p.last_name}`,
          meta: `${positionLabels[p.primary_position]}${p.jersey_number ? ` · n°${p.jersey_number}` : ""}`,
          current: p.team_id && p.team_id !== teamId ? `Actuellement : ${p.team_name}` : null,
          photo: p.photo,
        }));
      }
      const staff = await adminApi.staff({ status: "active" });
      return staff.map((s) => ({
        id: s.id,
        name: `${s.first_name} ${s.last_name}`,
        meta: staffProfileLabels[s.profile],
        current: s.teams.filter((t) => t.id !== teamId).map((t) => t.name).join(", ") || null,
        photo: null,
      }));
    },
  });
  const mutation = useMutation({
    mutationFn: (): Promise<unknown> => (kind === "players" ? adminApi.setTeamPlayers(teamId, [...ids]) : adminApi.setTeamStaff(teamId, [...ids])),
    onSuccess: () => onSaved(ids.size),
  });
  const visible = useMemo(
    () => (candidates.data ?? []).filter((c) => c.name.toLowerCase().includes(filter.toLowerCase())),
    [candidates.data, filter],
  );

  return (
    <Modal
      open
      size="md"
      title={kind === "players" ? "Gérer l’effectif" : "Gérer le staff affecté"}
      description={kind === "players" ? "Un joueur ne peut appartenir qu’à une seule équipe : le sélectionner le transfère ici." : "Un membre du staff peut être affecté à plusieurs équipes."}
      onClose={onClose}
      footer={
        <>
          <span className="modal-footer-note">{ids.size} sélectionné(s)</span>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="button" className="btn btn-primary" disabled={mutation.isPending} onClick={() => mutation.mutate()}>
            {mutation.isPending && <span className="button-spinner" />} Enregistrer
          </button>
        </>
      }
    >
      <input className="input" placeholder="Filtrer par nom" value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filtrer" />
      <QueryState isLoading={candidates.isLoading} error={candidates.error}>
        <ul className="checklist">
          {visible.map((candidate) => (
            <li key={candidate.id}>
              <label>
                <input
                  type="checkbox"
                  checked={ids.has(candidate.id)}
                  onChange={(event) => {
                    const next = new Set(ids);
                    if (event.target.checked) next.add(candidate.id);
                    else next.delete(candidate.id);
                    setIds(next);
                  }}
                />
                <Avatar name={candidate.name} src={candidate.photo} size="sm" />
                <span>
                  <strong>{candidate.name}</strong>
                  <small>{candidate.meta}{candidate.current ? ` — ${candidate.current}` : ""}</small>
                </span>
              </label>
            </li>
          ))}
          {visible.length === 0 && <li className="checklist-empty">Aucun résultat.</li>}
        </ul>
      </QueryState>
      {mutation.isError && <div className="form-error">{apiErrorMessage(mutation.error)}</div>}
    </Modal>
  );
}
