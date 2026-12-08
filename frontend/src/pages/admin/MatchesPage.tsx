import { useState, type FormEvent } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArchiveRestore, ChevronRight, Pencil, Plus, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge, DemoBadge, ResultPill, type BadgeTone } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextArea, TextInput, toNumber } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { Pagination } from "../../components/ui/Pagination";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { useSeasonOptions, useTeamOptions } from "../../hooks/useAdminOptions";
import { useDebounce } from "../../hooks/useDebounce";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { currentSeason, formatDateTime, fromLocalInput, matchStatusLabels, options, toLocalInput } from "../../lib/format";
import type { Match, MatchStatus } from "../../types";

const PAGE_SIZE = 10;
export const matchStatusTones: Record<MatchStatus, BadgeTone> = { scheduled: "blue", played: "green", postponed: "amber", cancelled: "slate" };

export function MatchesPage() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { options: teamOptions } = useTeamOptions();
  const { seasons } = useSeasonOptions();
  const [search, setSearch] = useState("");
  const [teamId, setTeamId] = useState("");
  const [season, setSeason] = useState("");
  const [status, setStatus] = useState("");
  const [archived, setArchived] = useState(false);
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Match | "new" | null>(null);
  const [archiving, setArchiving] = useState<Match | null>(null);
  const debouncedSearch = useDebounce(search);

  const query = useQuery({
    queryKey: ["matches", debouncedSearch, teamId, season, status, archived, page],
    queryFn: () =>
      adminApi.matches({ search: debouncedSearch, team_id: teamId, season, status, include_archived: archived, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  const archiveMutation = useMutation({
    mutationFn: (match: Match) => adminApi.archiveMatch(match.id),
    onSuccess: (match) => {
      setArchiving(null);
      void queryClient.invalidateQueries({ queryKey: ["matches"] });
      toast.success(match.archived_at ? "Match archivé." : "Match restauré.");
    },
    onError: (error) => {
      setArchiving(null);
      toast.error(apiErrorMessage(error));
    },
  });

  const reset = <T,>(setter: (value: T) => void) => (value: T) => {
    setter(value);
    setPage(1);
  };

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="ACTIVITÉ SPORTIVE"
        title="Matchs"
        description="Calendrier, résultats, compositions et statistiques individuelles."
        actions={<button type="button" className="btn btn-primary" onClick={() => setEditing("new")}><Plus size={16} /> Nouveau match</button>}
      />
      <section className="panel-card table-card">
        <div className="filter-bar">
          <label className="search-input">
            <Search size={16} />
            <input type="search" placeholder="Rechercher un adversaire" value={search} aria-label="Rechercher un adversaire" onChange={(e) => reset(setSearch)(e.target.value)} />
          </label>
          <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes les équipes" options={teamOptions} onChange={(e) => reset(setTeamId)(e.target.value)} />
          <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={seasons} onChange={(e) => reset(setSeason)(e.target.value)} />
          <SelectInput aria-label="Statut" value={status} placeholder="Tous les statuts" options={options(matchStatusLabels)} onChange={(e) => reset(setStatus)(e.target.value)} />
          <label className="toggle-check"><input type="checkbox" checked={archived} onChange={(e) => reset(setArchived)(e.target.checked)} /> Inclure les archivés</label>
        </div>
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement des matchs">
          {query.data?.items.length === 0 ? (
            <div className="table-empty"><EmptyState title="Aucun match" description="Aucun match ne correspond à ces critères." /></div>
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead><tr><th>Date</th><th>Rencontre</th><th>Compétition</th><th>Statut</th><th>Score</th><th>Rés.</th><th>Joueurs</th><th className="actions-col">Actions</th></tr></thead>
                <tbody>
                  {query.data?.items.map((match) => (
                    <tr key={match.id} className={match.archived_at ? "row-archived" : undefined}>
                      <td className="muted-cell">{formatDateTime(match.kickoff_at)}</td>
                      <td>
                        <Link to={`/admin/matchs/${match.id}`} className="link-cell">
                          <strong>{match.team_name} {match.is_home ? "vs" : "@"} {match.opponent}</strong>
                        </Link>{" "}
                        {match.is_demo && <DemoBadge />}
                        <small className="cell-sub">{match.is_home ? "Domicile" : "Extérieur"}{match.venue ? ` · ${match.venue}` : ""}</small>
                      </td>
                      <td className="muted-cell">{match.competition ?? "—"} · {match.season}</td>
                      <td><Badge tone={matchStatusTones[match.status]} dot>{matchStatusLabels[match.status]}</Badge>{match.archived_at && <Badge tone="slate">Archivé</Badge>}</td>
                      <td className="number-cell score-cell">{match.goals_for !== null ? `${match.goals_for} - ${match.goals_against}` : "—"}</td>
                      <td><ResultPill result={match.result} /></td>
                      <td className="number-cell">{match.participants || "—"}</td>
                      <td>
                        <div className="row-actions">
                          <button type="button" className="icon-button" title="Modifier" aria-label={`Modifier le match contre ${match.opponent}`} onClick={() => setEditing(match)}><Pencil size={16} /></button>
                          <button type="button" className="icon-button" title={match.archived_at ? "Restaurer" : "Archiver"} aria-label={`${match.archived_at ? "Restaurer" : "Archiver"} le match contre ${match.opponent}`} onClick={() => setArchiving(match)}>
                            {match.archived_at ? <ArchiveRestore size={16} /> : <Archive size={16} />}
                          </button>
                          <Link className="icon-button" title="Composition et statistiques" aria-label={`Ouvrir le match contre ${match.opponent}`} to={`/admin/matchs/${match.id}`}><ChevronRight size={16} /></Link>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {query.data && <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />}
        </QueryState>
      </section>

      {editing && (
        <MatchFormModal
          match={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(saved) => {
            setEditing(null);
            void queryClient.invalidateQueries({ queryKey: ["matches"] });
            void queryClient.invalidateQueries({ queryKey: ["match", saved.id] });
            void queryClient.invalidateQueries({ queryKey: ["teams", "filters"] });
            toast.success(editing === "new" ? "Match créé." : "Match mis à jour.");
          }}
        />
      )}
      <ConfirmDialog
        open={Boolean(archiving)}
        title={archiving?.archived_at ? "Restaurer ce match ?" : "Archiver ce match ?"}
        message={archiving?.archived_at ? "Le match réapparaîtra dans les listes et les statistiques." : "Le match et ses statistiques seront exclus des listes, indicateurs et rapports. Vous pourrez le restaurer."}
        confirmLabel={archiving?.archived_at ? "Restaurer" : "Archiver"}
        tone={archiving?.archived_at ? "primary" : "danger"}
        pending={archiveMutation.isPending}
        onClose={() => setArchiving(null)}
        onConfirm={() => archiving && archiveMutation.mutate(archiving)}
      />
    </div>
  );
}

export function MatchFormModal({ match, onClose, onSaved }: { match: Match | null; onClose: () => void; onSaved: (match: Match) => void }) {
  const { options: teamOptions, teams } = useTeamOptions();
  const [form, setForm] = useState({
    team_id: match?.team_id ?? "",
    opponent: match?.opponent ?? "",
    kickoff_at: toLocalInput(match?.kickoff_at),
    venue: match?.venue ?? "",
    competition: match?.competition ?? "",
    season: match?.season ?? currentSeason(),
    is_home: match?.is_home ?? true,
    status: match?.status ?? ("scheduled" as MatchStatus),
    goals_for: match?.goals_for?.toString() ?? "",
    goals_against: match?.goals_against?.toString() ?? "",
    notes: match?.notes ?? "",
  });
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));
  const played = form.status === "played";

  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        ...form,
        kickoff_at: fromLocalInput(form.kickoff_at),
        venue: form.venue || null,
        competition: form.competition || null,
        notes: form.notes || null,
        goals_for: played ? toNumber(form.goals_for) : null,
        goals_against: played ? toNumber(form.goals_against) : null,
      };
      return match ? adminApi.updateMatch(match.id, body) : adminApi.createMatch(body);
    },
    onSuccess: onSaved,
  });
  const errors = apiFieldErrors(mutation.error);

  function submit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate();
  }

  return (
    <Modal
      open
      size="lg"
      title={match ? "Modifier le match" : "Nouveau match"}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="match-form" className="btn btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <span className="button-spinner" />} Enregistrer
          </button>
        </>
      }
    >
      <form id="match-form" onSubmit={submit}>
        <FormGrid>
          <Field label="Équipe" required error={errors.team_id}>
            <SelectInput
              required
              value={form.team_id}
              placeholder="Choisir une équipe"
              options={teamOptions}
              onChange={(e) => {
                const team = teams.find((t) => t.id === e.target.value);
                set({ team_id: e.target.value, season: team?.season ?? form.season, competition: form.competition || team?.competition || "" });
              }}
            />
          </Field>
          <Field label="Adversaire" required error={errors.opponent}><TextInput required minLength={2} maxLength={100} value={form.opponent} onChange={(e) => set({ opponent: e.target.value })} /></Field>
          <Field label="Date et heure" required error={errors.kickoff_at}><TextInput type="datetime-local" required value={form.kickoff_at} onChange={(e) => set({ kickoff_at: e.target.value })} /></Field>
          <Field label="Lieu" required>
            <SelectInput value={form.is_home ? "home" : "away"} options={[{ value: "home", label: "Domicile" }, { value: "away", label: "Extérieur" }]} onChange={(e) => set({ is_home: e.target.value === "home" })} />
          </Field>
          <Field label="Stade" error={errors.venue}><TextInput maxLength={120} value={form.venue} onChange={(e) => set({ venue: e.target.value })} /></Field>
          <Field label="Compétition" error={errors.competition}><TextInput maxLength={100} value={form.competition} onChange={(e) => set({ competition: e.target.value })} /></Field>
          <Field label="Saison" required error={errors.season} hint="Format AAAA-AAAA"><TextInput required pattern="\d{4}-\d{4}" value={form.season} onChange={(e) => set({ season: e.target.value })} /></Field>
          <Field label="Statut" required>
            <SelectInput value={form.status} options={options(matchStatusLabels)} onChange={(e) => set({ status: e.target.value as MatchStatus })} />
          </Field>
          {played && (
            <>
              <Field label="Buts marqués" required error={errors.goals_for}><TextInput type="number" min={0} max={30} required value={form.goals_for} onChange={(e) => set({ goals_for: e.target.value })} /></Field>
              <Field label="Buts encaissés" required error={errors.goals_against}><TextInput type="number" min={0} max={30} required value={form.goals_against} onChange={(e) => set({ goals_against: e.target.value })} /></Field>
            </>
          )}
          <Field label="Notes" wide><TextArea maxLength={2000} value={form.notes} onChange={(e) => set({ notes: e.target.value })} /></Field>
        </FormGrid>
        {!played && <p className="field-hint">Le score et les statistiques individuelles se saisissent lorsque le statut est « Joué ».</p>}
        <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}
