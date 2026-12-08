import { useRef, useState, type FormEvent } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArchiveRestore, FileUp, LayoutGrid, List, Pencil, Plus, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { Avatar } from "../../components/ui/Avatar";
import { Badge, DemoBadge } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextInput, toNumber } from "../../components/ui/Field";
import { ImageInput } from "../../components/ui/ImageInput";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { Pagination } from "../../components/ui/Pagination";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { useTeamOptions } from "../../hooks/useAdminOptions";
import { useDebounce } from "../../hooks/useDebounce";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { absenceLabels, footLabels, options, positionLabels, sportStatusLabels, todayIso } from "../../lib/format";
import type { Player, Position, SportStatus, StrongFoot } from "../../types";

const PAGE_SIZE = 12;

export function AvailabilityBadge({ player }: { player: Player }) {
  if (player.availability.status === "available") return <Badge tone="green" dot>Disponible</Badge>;
  return <Badge tone="red" dot>{absenceLabels[player.availability.reason!]}</Badge>;
}

export function PlayersPage() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { options: teamOptions } = useTeamOptions();
  const [view, setView] = useState<"table" | "cards">("table");
  const [search, setSearch] = useState("");
  const [teamId, setTeamId] = useState("");
  const [position, setPosition] = useState("");
  const [availability, setAvailability] = useState("");
  const [status, setStatus] = useState("active");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Player | "new" | null>(null);
  const [importing, setImporting] = useState(false);
  const [archiving, setArchiving] = useState<Player | null>(null);
  const debouncedSearch = useDebounce(search);

  const query = useQuery({
    queryKey: ["players", debouncedSearch, teamId, position, availability, status, page],
    queryFn: () =>
      adminApi.players({ search: debouncedSearch, team_id: teamId, position, availability, status, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  const archiveMutation = useMutation({
    mutationFn: (player: Player) => adminApi.updatePlayer(player.id, { status: player.status === "active" ? "archived" : "active" }),
    onSuccess: (player) => {
      setArchiving(null);
      void queryClient.invalidateQueries({ queryKey: ["players"] });
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
      toast.success(player.status === "archived" ? "Joueur archivé." : "Joueur restauré.");
    },
    onError: (error) => {
      setArchiving(null);
      toast.error(apiErrorMessage(error));
    },
  });

  const resetPage = <T,>(setter: (value: T) => void) => (value: T) => {
    setter(value);
    setPage(1);
  };

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="EFFECTIF"
        title="Joueurs"
        description="Profils sportifs, affectations, disponibilité et association aux comptes PLAYER."
        actions={
          <>
            <button type="button" className="btn btn-ghost" onClick={() => setImporting(true)}><FileUp size={16} /> Importer CSV</button>
            <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}><Plus size={16} /> Ajouter un joueur</button>
          </>
        }
      />

      <section className="panel-card table-card">
        <div className="filter-bar">
          <label className="search-input">
            <Search size={16} />
            <input type="search" placeholder="Nom, prénom ou nationalité" value={search} aria-label="Rechercher un joueur" onChange={(e) => resetPage(setSearch)(e.target.value)} />
          </label>
          <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes les équipes" options={teamOptions} onChange={(e) => resetPage(setTeamId)(e.target.value)} />
          <SelectInput aria-label="Poste" value={position} placeholder="Tous les postes" options={options(positionLabels)} onChange={(e) => resetPage(setPosition)(e.target.value)} />
          <SelectInput
            aria-label="Disponibilité"
            value={availability}
            placeholder="Toute disponibilité"
            options={[{ value: "available", label: "Disponibles" }, { value: "unavailable", label: "Indisponibles" }]}
            onChange={(e) => resetPage(setAvailability)(e.target.value)}
          />
          <SelectInput aria-label="Statut" value={status} placeholder="Tous" options={[{ value: "active", label: "Actifs" }, { value: "archived", label: "Archivés" }]} onChange={(e) => resetPage(setStatus)(e.target.value)} />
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
                <thead><tr><th>N°</th><th>Joueur</th><th>Poste</th><th>Équipe</th><th>Âge</th><th>Statut sportif</th><th>Disponibilité</th><th className="actions-col">Actions</th></tr></thead>
                <tbody>
                  {query.data?.items.map((player) => (
                    <tr key={player.id}>
                      <td className="number-cell">{player.jersey_number ?? "—"}</td>
                      <td>
                        <Link to={`/admin/joueurs/${player.id}`} className="user-cell link-cell">
                          <Avatar name={`${player.first_name} ${player.last_name}`} src={player.photo} />
                          <div>
                            <strong>{player.first_name} {player.last_name} {player.is_demo && <DemoBadge />}</strong>
                            <small>{player.nationality ?? "Nationalité non renseignée"}</small>
                          </div>
                        </Link>
                      </td>
                      <td>{positionLabels[player.primary_position]}</td>
                      <td>{player.team_name ?? <span className="muted-cell">Sans équipe</span>}</td>
                      <td className="muted-cell">{player.age ?? "—"}</td>
                      <td>{sportStatusLabels[player.sport_status]}</td>
                      <td><AvailabilityBadge player={player} /></td>
                      <td>
                        <div className="row-actions">
                          <button type="button" className="icon-button" title="Modifier" aria-label={`Modifier ${player.first_name} ${player.last_name}`} onClick={() => setEditing(player)}><Pencil size={16} /></button>
                          <button type="button" className="icon-button" title={player.status === "active" ? "Archiver" : "Restaurer"} aria-label={`${player.status === "active" ? "Archiver" : "Restaurer"} ${player.first_name}`} onClick={() => setArchiving(player)}>
                            {player.status === "active" ? <Archive size={16} /> : <ArchiveRestore size={16} />}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="player-card-grid">
              {query.data?.items.map((player) => (
                <Link key={player.id} to={`/admin/joueurs/${player.id}`} className="player-card">
                  <span className="player-card-number">{player.jersey_number ?? "—"}</span>
                  <Avatar name={`${player.first_name} ${player.last_name}`} src={player.photo} size="xl" />
                  <strong>{player.first_name} {player.last_name}</strong>
                  <small>{positionLabels[player.primary_position]} · {player.team_name ?? "Sans équipe"}</small>
                  <div className="player-card-meta">
                    <span>{player.age ? `${player.age} ans` : "—"}</span>
                    <span>{player.height_cm ? `${player.height_cm} cm` : "—"}</span>
                    <span>{player.strong_foot ? footLabels[player.strong_foot] : "—"}</span>
                  </div>
                  <AvailabilityBadge player={player} />
                  {player.is_demo && <DemoBadge />}
                </Link>
              ))}
            </div>
          )}
          {query.data && <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />}
        </QueryState>
      </section>

      {editing && (
        <PlayerFormModal
          player={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(player) => {
            setEditing(null);
            void queryClient.invalidateQueries({ queryKey: ["players"] });
            void queryClient.invalidateQueries({ queryKey: ["player", player.id] });
            void queryClient.invalidateQueries({ queryKey: ["teams"] });
            toast.success(editing === "new" ? "Joueur ajouté." : "Profil mis à jour.");
          }}
        />
      )}
      {importing && (
        <ImportModal
          onClose={() => setImporting(false)}
          onImported={(count) => {
            setImporting(false);
            void queryClient.invalidateQueries({ queryKey: ["players"] });
            void queryClient.invalidateQueries({ queryKey: ["teams"] });
            toast.success(`${count} joueur(s) importé(s).`);
          }}
        />
      )}
      <ConfirmDialog
        open={Boolean(archiving)}
        title={archiving?.status === "active" ? "Archiver ce joueur ?" : "Restaurer ce joueur ?"}
        message={
          archiving?.status === "active"
            ? `${archiving.first_name} ${archiving.last_name} sera retiré de son équipe. Ses statistiques et son historique sont conservés.`
            : `${archiving?.first_name} ${archiving?.last_name} redeviendra actif (sans équipe).`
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

export function PlayerFormModal({ player, onClose, onSaved }: { player: Player | null; onClose: () => void; onSaved: (player: Player) => void }) {
  const { options: teamOptions } = useTeamOptions();
  const accounts = useQuery({ queryKey: ["users", "player-unlinked"], queryFn: () => adminApi.users({ role: "player", unlinked: true, page_size: 100 }) });
  const [form, setForm] = useState({
    first_name: player?.first_name ?? "",
    last_name: player?.last_name ?? "",
    photo: player?.photo ?? null,
    birth_date: player?.birth_date ?? "",
    nationality: player?.nationality ?? "",
    jersey_number: player?.jersey_number?.toString() ?? "",
    primary_position: player?.primary_position ?? ("CM" as Position),
    secondary_position: player?.secondary_position ?? "",
    strong_foot: player?.strong_foot ?? "",
    height_cm: player?.height_cm?.toString() ?? "",
    weight_kg: player?.weight_kg?.toString() ?? "",
    team_id: player?.team_id ?? "",
    joined_at: player?.joined_at ?? "",
    sport_status: player?.sport_status ?? ("professional" as SportStatus),
    user_id: player?.user_id ?? "",
  });
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));

  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        ...form,
        birth_date: form.birth_date || null,
        nationality: form.nationality || null,
        jersey_number: toNumber(form.jersey_number),
        secondary_position: (form.secondary_position || null) as Position | null,
        strong_foot: (form.strong_foot || null) as StrongFoot | null,
        height_cm: toNumber(form.height_cm),
        weight_kg: toNumber(form.weight_kg),
        team_id: form.team_id || null,
        joined_at: form.joined_at || null,
        user_id: form.user_id || null,
      };
      return player ? adminApi.updatePlayer(player.id, body) : adminApi.createPlayer(body);
    },
    onSuccess: onSaved,
  });
  const errors = apiFieldErrors(mutation.error);
  const accountOptions = [
    ...(player?.user_id && player.user_email ? [{ value: player.user_id, label: player.user_email }] : []),
    ...(accounts.data?.items ?? []).map((u) => ({ value: u.id, label: u.email })),
  ];

  function submit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate();
  }

  return (
    <Modal
      open
      size="xl"
      title={player ? `Modifier ${player.first_name} ${player.last_name}` : "Ajouter un joueur"}
      description="Le profil sportif est distinct du compte de connexion PLAYER."
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="player-form" className="btn btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <span className="button-spinner" />} Enregistrer
          </button>
        </>
      }
    >
      <form id="player-form" onSubmit={submit}>
        <ImageInput name={`${form.first_name} ${form.last_name}`} value={form.photo} onChange={(photo) => set({ photo })} />
        <h4 className="form-section-title">Identité</h4>
        <FormGrid>
          <Field label="Prénom" required error={errors.first_name}><TextInput required maxLength={80} value={form.first_name} onChange={(e) => set({ first_name: e.target.value })} /></Field>
          <Field label="Nom" required error={errors.last_name}><TextInput required maxLength={80} value={form.last_name} onChange={(e) => set({ last_name: e.target.value })} /></Field>
          <Field label="Date de naissance" error={errors.birth_date}><TextInput type="date" max={todayIso()} value={form.birth_date} onChange={(e) => set({ birth_date: e.target.value })} /></Field>
          <Field label="Nationalité" error={errors.nationality}><TextInput maxLength={60} value={form.nationality} onChange={(e) => set({ nationality: e.target.value })} /></Field>
        </FormGrid>
        <h4 className="form-section-title">Profil sportif</h4>
        <FormGrid>
          <Field label="Poste principal" required error={errors.primary_position}>
            <SelectInput value={form.primary_position} options={options(positionLabels)} onChange={(e) => set({ primary_position: e.target.value as Position })} />
          </Field>
          <Field label="Poste secondaire" error={errors.secondary_position}>
            <SelectInput value={form.secondary_position} placeholder="Aucun" options={options(positionLabels).filter((o) => o.value !== form.primary_position)} onChange={(e) => set({ secondary_position: e.target.value })} />
          </Field>
          <Field label="Pied fort"><SelectInput value={form.strong_foot} placeholder="Non renseigné" options={options(footLabels)} onChange={(e) => set({ strong_foot: e.target.value })} /></Field>
          <Field label="Numéro de maillot" error={errors.jersey_number} hint="Unique dans l’équipe (1 à 99)"><TextInput type="number" min={1} max={99} value={form.jersey_number} onChange={(e) => set({ jersey_number: e.target.value })} /></Field>
          <Field label="Taille (cm)" error={errors.height_cm}><TextInput type="number" min={140} max={220} value={form.height_cm} onChange={(e) => set({ height_cm: e.target.value })} /></Field>
          <Field label="Poids (kg)" error={errors.weight_kg}><TextInput type="number" min={40} max={130} step={0.1} value={form.weight_kg} onChange={(e) => set({ weight_kg: e.target.value })} /></Field>
          <Field label="Statut sportif"><SelectInput value={form.sport_status} options={options(sportStatusLabels)} onChange={(e) => set({ sport_status: e.target.value as SportStatus })} /></Field>
        </FormGrid>
        <h4 className="form-section-title">Club et compte</h4>
        <FormGrid>
          <Field label="Équipe" error={errors.team_id}><SelectInput value={form.team_id} placeholder="Sans équipe" options={teamOptions} onChange={(e) => set({ team_id: e.target.value })} /></Field>
          <Field label="Date d’intégration" error={errors.joined_at}><TextInput type="date" max={todayIso()} value={form.joined_at} onChange={(e) => set({ joined_at: e.target.value })} /></Field>
          <Field label="Compte PLAYER associé" wide hint="Permettra au joueur de consulter ses données dans son espace.">
            <SelectInput value={form.user_id} placeholder="Aucun compte" options={accountOptions} onChange={(e) => set({ user_id: e.target.value })} />
          </Field>
        </FormGrid>
        <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}

const CSV_TEMPLATE =
  "first_name;last_name;birth_date;nationality;jersey_number;primary_position;secondary_position;strong_foot;height_cm;weight_kg;team;joined_at;sport_status\n" +
  "Prénom;Nom;2001-04-12;Maroc;14;CM;AM;right;178;72.5;Nom exact de l’équipe;2025-07-01;professional\n";

function ImportModal({ onClose, onImported }: { onClose: () => void; onImported: (count: number) => void }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<{ name: string; content: string } | null>(null);
  const mutation = useMutation({
    mutationFn: () => adminApi.importPlayers(file!.content),
    onSuccess: (result) => {
      if (result.created > 0) onImported(result.created);
    },
  });
  const result = mutation.data;

  function downloadTemplate() {
    const url = URL.createObjectURL(new Blob(["﻿" + CSV_TEMPLATE], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "modele-import-joueurs.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <Modal
      open
      size="md"
      title="Importer des joueurs"
      description="Fichier CSV (séparateur « ; » ou « , »). L’import est refusé en entier si une ligne est invalide."
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Fermer</button>
          <button type="button" className="btn btn-primary" disabled={!file || mutation.isPending} onClick={() => mutation.mutate()}>
            {mutation.isPending && <span className="button-spinner" />} Importer
          </button>
        </>
      }
    >
      <div className="import-drop" onClick={() => inputRef.current?.click()} role="button" tabIndex={0} onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}>
        <FileUp size={22} />
        <strong>{file ? file.name : "Choisir un fichier CSV"}</strong>
        <small>Colonnes obligatoires : first_name, last_name, primary_position</small>
      </div>
      <input
        ref={inputRef}
        type="file"
        accept=".csv,text/csv"
        hidden
        onChange={async (event) => {
          const selected = event.target.files?.[0];
          event.target.value = "";
          if (!selected) return;
          mutation.reset();
          setFile({ name: selected.name, content: await selected.text() });
        }}
      />
      <button type="button" className="text-button" onClick={downloadTemplate}>Télécharger le modèle CSV</button>
      <p className="field-hint">Postes : GK, CB, LB, RB, DM, CM, AM, LW, RW, ST · Pied : left, right, both · Statut : professional, amateur, academy, loaned · Dates : AAAA-MM-JJ</p>
      {mutation.isError && <FormError message={apiErrorMessage(mutation.error)} />}
      {result && result.errors.length > 0 && (
        <div className="import-errors" role="alert">
          <strong>{result.errors.length} ligne(s) invalide(s) — aucun joueur importé</strong>
          <ul>
            {result.errors.slice(0, 12).map((error) => (
              <li key={`${error.line}-${error.message}`}>Ligne {error.line} : {error.message}</li>
            ))}
          </ul>
        </div>
      )}
    </Modal>
  );
}
