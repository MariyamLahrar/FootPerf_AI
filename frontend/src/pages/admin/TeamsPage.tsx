import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArchiveRestore, ChevronRight, Pencil, Plus, Search, Shield, Trophy, UsersRound } from "lucide-react";
import { Link } from "react-router-dom";
import { Avatar } from "../../components/ui/Avatar";
import { Badge, DemoBadge } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextArea, TextInput } from "../../components/ui/Field";
import { ImageInput } from "../../components/ui/ImageInput";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { useSeasonOptions } from "../../hooks/useAdminOptions";
import { useDebounce } from "../../hooks/useDebounce";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { currentSeason } from "../../lib/format";
import type { Team } from "../../types";

export function TeamsPage() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { seasons, categories } = useSeasonOptions();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("active");
  const [season, setSeason] = useState("");
  const [category, setCategory] = useState("");
  const [editing, setEditing] = useState<Team | "new" | null>(null);
  const [archiving, setArchiving] = useState<Team | null>(null);
  const debouncedSearch = useDebounce(search);

  const query = useQuery({
    queryKey: ["teams", "list", debouncedSearch, status, season, category],
    queryFn: () => adminApi.teams({ search: debouncedSearch, status, season, category }),
  });

  const archiveMutation = useMutation({
    mutationFn: (team: Team) => adminApi.updateTeam(team.id, { status: team.status === "active" ? "archived" : "active" }),
    onSuccess: (team) => {
      setArchiving(null);
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
      toast.success(team.status === "archived" ? "Équipe archivée." : "Équipe restaurée.");
    },
    onError: (error) => {
      setArchiving(null);
      toast.error(apiErrorMessage(error));
    },
  });

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="EFFECTIF"
        title="Équipes"
        description="Organisez vos équipes par saison et catégorie, puis affectez joueurs et staff."
        actions={
          <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>
            <Plus size={16} /> Nouvelle équipe
          </button>
        }
      />

      <div className="filter-bar filter-bar-standalone">
        <label className="search-input">
          <Search size={16} />
          <input type="search" placeholder="Rechercher une équipe ou compétition" value={search} aria-label="Rechercher une équipe" onChange={(e) => setSearch(e.target.value)} />
        </label>
        <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={seasons} onChange={(e) => setSeason(e.target.value)} />
        <SelectInput aria-label="Catégorie" value={category} placeholder="Toutes les catégories" options={categories.map((c) => ({ value: c, label: c }))} onChange={(e) => setCategory(e.target.value)} />
        <SelectInput
          aria-label="Statut"
          value={status}
          placeholder="Tous les statuts"
          options={[{ value: "active", label: "Actives" }, { value: "archived", label: "Archivées" }]}
          onChange={(e) => setStatus(e.target.value)}
        />
      </div>

      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement des équipes">
        {query.data?.length === 0 ? (
          <section className="panel-card table-empty">
            <EmptyState title="Aucune équipe" description="Aucune équipe ne correspond à ces critères. Créez une équipe pour commencer." />
          </section>
        ) : (
          <div className="card-grid">
            {query.data?.map((team) => (
              <article key={team.id} className={`panel-card team-card${team.status === "archived" ? " is-archived" : ""}`}>
                <div className="team-card-head">
                  <Avatar name={team.name} src={team.logo} size="lg" square />
                  <div>
                    <h3>{team.name}</h3>
                    <p>{team.category} · {team.season}</p>
                  </div>
                  {team.is_demo && <DemoBadge />}
                </div>
                <p className="team-card-competition"><Trophy size={14} /> {team.competition ?? "Compétition non renseignée"}</p>
                <div className="team-card-stats">
                  <span><UsersRound size={15} /> <strong>{team.players_count}</strong> joueurs</span>
                  <span><Shield size={15} /> <strong>{team.staff_count}</strong> staff</span>
                  <Badge tone={team.status === "active" ? "green" : "slate"} dot>{team.status === "active" ? "Active" : "Archivée"}</Badge>
                </div>
                <div className="team-card-actions">
                  <button type="button" className="icon-button" title="Modifier" aria-label={`Modifier ${team.name}`} onClick={() => setEditing(team)}>
                    <Pencil size={16} />
                  </button>
                  <button type="button" className="icon-button" title={team.status === "active" ? "Archiver" : "Restaurer"} aria-label={`${team.status === "active" ? "Archiver" : "Restaurer"} ${team.name}`} onClick={() => setArchiving(team)}>
                    {team.status === "active" ? <Archive size={16} /> : <ArchiveRestore size={16} />}
                  </button>
                  <Link className="btn btn-ghost btn-sm" to={`/admin/equipes/${team.id}`}>
                    Fiche équipe <ChevronRight size={15} />
                  </Link>
                </div>
              </article>
            ))}
          </div>
        )}
      </QueryState>

      {editing && (
        <TeamFormModal
          team={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(saved) => {
            setEditing(null);
            void queryClient.invalidateQueries({ queryKey: ["teams"] });
            void queryClient.invalidateQueries({ queryKey: ["team", saved.id] });
            toast.success(editing === "new" ? "Équipe créée." : "Équipe mise à jour.");
          }}
        />
      )}

      <ConfirmDialog
        open={Boolean(archiving)}
        title={archiving?.status === "active" ? "Archiver cette équipe ?" : "Restaurer cette équipe ?"}
        message={
          archiving?.status === "active"
            ? `${archiving?.name} n’apparaîtra plus dans les listes actives. Ses matchs, entraînements et son historique sont conservés.`
            : `${archiving?.name} redeviendra active.`
        }
        confirmLabel={archiving?.status === "active" ? "Archiver" : "Restaurer"}
        tone={archiving?.status === "active" ? "danger" : "primary"}
        pending={archiveMutation.isPending}
        onClose={() => setArchiving(null)}
        onConfirm={() => archiving && archiveMutation.mutate(archiving)}
      />
    </div>
  );
}

export function TeamFormModal({ team, onClose, onSaved }: { team: Team | null; onClose: () => void; onSaved: (team: Team) => void }) {
  const [form, setForm] = useState({
    name: team?.name ?? "",
    logo: team?.logo ?? null,
    category: team?.category ?? "Senior",
    season: team?.season ?? currentSeason(),
    competition: team?.competition ?? "",
    description: team?.description ?? "",
  });
  const mutation = useMutation({
    mutationFn: () => (team ? adminApi.updateTeam(team.id, form) : adminApi.createTeam(form)),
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
      title={team ? "Modifier l’équipe" : "Nouvelle équipe"}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="team-form" className="btn btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <span className="button-spinner" />} {team ? "Enregistrer" : "Créer l’équipe"}
          </button>
        </>
      }
    >
      <form id="team-form" onSubmit={submit}>
        <ImageInput label="Logo" name={form.name} value={form.logo} onChange={(logo) => setForm({ ...form, logo })} />
        <FormGrid>
          <Field label="Nom de l’équipe" required wide error={errors.name}>
            <TextInput required minLength={2} maxLength={100} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </Field>
          <Field label="Catégorie" required error={errors.category} hint="Ex. Senior, U19, U17, Féminine">
            <TextInput required list="team-categories" maxLength={50} value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
            <datalist id="team-categories">
              {["Senior", "Réserve", "U21", "U19", "U17", "U15", "Féminine"].map((c) => <option key={c} value={c} />)}
            </datalist>
          </Field>
          <Field label="Saison" required error={errors.season} hint="Format AAAA-AAAA">
            <TextInput required pattern="\d{4}-\d{4}" value={form.season} onChange={(e) => setForm({ ...form, season: e.target.value })} />
          </Field>
          <Field label="Compétition" wide error={errors.competition}>
            <TextInput maxLength={100} value={form.competition} onChange={(e) => setForm({ ...form, competition: e.target.value })} />
          </Field>
          <Field label="Description" wide error={errors.description}>
            <TextArea maxLength={2000} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </Field>
        </FormGrid>
        <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}
