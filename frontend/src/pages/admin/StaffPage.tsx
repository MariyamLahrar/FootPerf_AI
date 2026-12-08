import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Eye, Mail, Pencil, Phone, Plus, Power, Search } from "lucide-react";
import { Avatar } from "../../components/ui/Avatar";
import { Badge, DemoBadge, type BadgeTone } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextArea, TextInput } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { useTeamOptions } from "../../hooks/useAdminOptions";
import { useDebounce } from "../../hooks/useDebounce";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { options, staffProfileLabels, staffStatusLabels } from "../../lib/format";
import type { StaffMember, StaffProfile, StaffStatus } from "../../types";

const statusTones: Record<StaffStatus, BadgeTone> = { active: "green", inactive: "amber", archived: "slate" };
const capabilityLabels: Record<string, string> = {
  view_team: "Consulter ses équipes",
  view_performance: "Consulter les performances",
  manage_lineup: "Gérer les compositions",
  edit_match_stats: "Saisir les statistiques de match",
  manage_training: "Planifier les entraînements",
  edit_physical_data: "Saisir les données physiques",
  view_availability: "Consulter la disponibilité",
  manage_availability: "Gérer les indisponibilités",
  view_medical: "Consulter le dossier médical",
  edit_medical: "Mettre à jour le dossier médical",
  view_reports: "Consulter les rapports",
};

export function StaffPage() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { options: teamOptions } = useTeamOptions();
  const [search, setSearch] = useState("");
  const [profile, setProfile] = useState("");
  const [status, setStatus] = useState("active");
  const [teamId, setTeamId] = useState("");
  const [editing, setEditing] = useState<StaffMember | "new" | null>(null);
  const [viewing, setViewing] = useState<StaffMember | null>(null);
  const [statusChange, setStatusChange] = useState<{ member: StaffMember; status: StaffStatus } | null>(null);
  const debouncedSearch = useDebounce(search);

  const query = useQuery({
    queryKey: ["staff", debouncedSearch, profile, status, teamId],
    queryFn: () => adminApi.staff({ search: debouncedSearch, profile, status, team_id: teamId }),
  });
  const capabilities = useQuery({ queryKey: ["staff-capabilities"], queryFn: adminApi.staffCapabilities, staleTime: Infinity });

  const statusMutation = useMutation({
    mutationFn: (change: { member: StaffMember; status: StaffStatus }) => adminApi.updateStaff(change.member.id, { status: change.status }),
    onSuccess: (member) => {
      setStatusChange(null);
      void queryClient.invalidateQueries({ queryKey: ["staff"] });
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
      toast.success(`Profil ${staffStatusLabels[member.status].toLowerCase()}.`);
    },
    onError: (error) => {
      setStatusChange(null);
      toast.error(apiErrorMessage(error));
    },
  });

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="EFFECTIF"
        title="Staff"
        description="Entraîneurs, préparateurs physiques, analystes et staff médical, avec leurs affectations."
        actions={<button type="button" className="btn btn-primary" onClick={() => setEditing("new")}><Plus size={16} /> Ajouter un membre</button>}
      />

      <section className="panel-card table-card">
        <div className="filter-bar">
          <label className="search-input">
            <Search size={16} />
            <input type="search" placeholder="Rechercher un membre" value={search} aria-label="Rechercher un membre du staff" onChange={(e) => setSearch(e.target.value)} />
          </label>
          <SelectInput aria-label="Profil" value={profile} placeholder="Tous les profils" options={options(staffProfileLabels)} onChange={(e) => setProfile(e.target.value)} />
          <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes les équipes" options={teamOptions} onChange={(e) => setTeamId(e.target.value)} />
          <SelectInput aria-label="Statut" value={status} placeholder="Tous les statuts" options={options(staffStatusLabels)} onChange={(e) => setStatus(e.target.value)} />
        </div>

        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement du staff">
          {query.data?.length === 0 ? (
            <div className="table-empty"><EmptyState title="Aucun membre du staff" description="Aucun profil ne correspond à ces critères." /></div>
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead><tr><th>Membre</th><th>Profil</th><th>Équipes affectées</th><th>Compte</th><th>Statut</th><th className="actions-col">Actions</th></tr></thead>
                <tbody>
                  {query.data?.map((member) => (
                    <tr key={member.id}>
                      <td>
                        <div className="user-cell">
                          <Avatar name={`${member.first_name} ${member.last_name}`} />
                          <div>
                            <strong>{member.first_name} {member.last_name} {member.is_demo && <DemoBadge />}</strong>
                            <small>{member.email ?? "Pas d’e-mail de contact"}</small>
                          </div>
                        </div>
                      </td>
                      <td><Badge tone="blue">{staffProfileLabels[member.profile]}</Badge></td>
                      <td>{member.teams.length ? <div className="chip-list">{member.teams.map((t) => <span key={t.id} className="chip">{t.name}</span>)}</div> : <span className="muted-cell">Aucune</span>}</td>
                      <td className="muted-cell">{member.user_email ?? "Non associé"}</td>
                      <td><Badge tone={statusTones[member.status]} dot>{staffStatusLabels[member.status]}</Badge></td>
                      <td>
                        <div className="row-actions">
                          <button type="button" className="icon-button" title="Consulter" aria-label={`Consulter ${member.first_name} ${member.last_name}`} onClick={() => setViewing(member)}><Eye size={16} /></button>
                          <button type="button" className="icon-button" title="Modifier" aria-label={`Modifier ${member.first_name} ${member.last_name}`} onClick={() => setEditing(member)}><Pencil size={16} /></button>
                          {member.status !== "archived" && (
                            <button type="button" className="icon-button" title={member.status === "active" ? "Désactiver" : "Réactiver"} aria-label={`${member.status === "active" ? "Désactiver" : "Réactiver"} ${member.first_name}`} onClick={() => setStatusChange({ member, status: member.status === "active" ? "inactive" : "active" })}><Power size={16} /></button>
                          )}
                          <button type="button" className="icon-button danger" title={member.status === "archived" ? "Restaurer" : "Archiver"} aria-label={`${member.status === "archived" ? "Restaurer" : "Archiver"} ${member.first_name}`} onClick={() => setStatusChange({ member, status: member.status === "archived" ? "active" : "archived" })}><Archive size={16} /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </QueryState>
      </section>

      {editing && (
        <StaffFormModal
          member={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            void queryClient.invalidateQueries({ queryKey: ["staff"] });
            void queryClient.invalidateQueries({ queryKey: ["teams"] });
            void queryClient.invalidateQueries({ queryKey: ["users"] });
            toast.success(editing === "new" ? "Membre du staff ajouté." : "Fiche mise à jour.");
          }}
        />
      )}

      <Modal open={Boolean(viewing)} title="Fiche staff" size="md" onClose={() => setViewing(null)}>
        {viewing && (
          <div className="detail-sheet">
            <div className="detail-sheet-head">
              <Avatar name={`${viewing.first_name} ${viewing.last_name}`} size="lg" />
              <div>
                <h3>{viewing.first_name} {viewing.last_name}</h3>
                <p>{staffProfileLabels[viewing.profile]} · <Badge tone={statusTones[viewing.status]} dot>{staffStatusLabels[viewing.status]}</Badge></p>
              </div>
            </div>
            <dl className="detail-list">
              <div><dt><Mail size={14} /> E-mail</dt><dd>{viewing.email ?? "—"}</dd></div>
              <div><dt><Phone size={14} /> Téléphone</dt><dd>{viewing.phone ?? "—"}</dd></div>
              <div><dt>Compte associé</dt><dd>{viewing.user_email ?? "Aucun"}</dd></div>
              <div><dt>Équipes</dt><dd>{viewing.teams.map((t) => t.name).join(", ") || "Aucune"}</dd></div>
            </dl>
            <h4 className="detail-subtitle">Responsabilités</h4>
            <p className="detail-text">{viewing.responsibilities ?? "Non renseignées."}</p>
            <h4 className="detail-subtitle">Permissions métier (futur espace STAFF)</h4>
            <div className="chip-list">
              {(capabilities.data?.[viewing.profile] ?? []).map((cap) => <span key={cap} className="chip chip-green">{capabilityLabels[cap] ?? cap}</span>)}
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(statusChange)}
        title={statusChange?.status === "archived" ? "Archiver ce profil ?" : statusChange?.status === "inactive" ? "Désactiver ce profil ?" : "Réactiver ce profil ?"}
        message={
          statusChange?.status === "archived"
            ? `${statusChange.member.first_name} ${statusChange.member.last_name} sera retiré(e) de toutes ses équipes. Son historique est conservé.`
            : `Le statut de ${statusChange?.member.first_name} ${statusChange?.member.last_name} passera à « ${statusChange ? staffStatusLabels[statusChange.status] : ""} ».`
        }
        confirmLabel={statusChange?.status === "archived" ? "Archiver" : "Confirmer"}
        tone={statusChange?.status === "active" ? "primary" : "danger"}
        pending={statusMutation.isPending}
        onClose={() => setStatusChange(null)}
        onConfirm={() => statusChange && statusMutation.mutate(statusChange)}
      />
    </div>
  );
}

function StaffFormModal({ member, onClose, onSaved }: { member: StaffMember | null; onClose: () => void; onSaved: () => void }) {
  const { teams } = useTeamOptions();
  const accounts = useQuery({
    queryKey: ["users", "staff-unlinked"],
    queryFn: () => adminApi.users({ role: "staff", unlinked: true, page_size: 100 }),
  });
  const [form, setForm] = useState({
    first_name: member?.first_name ?? "",
    last_name: member?.last_name ?? "",
    email: member?.email ?? "",
    phone: member?.phone ?? "",
    profile: (member?.profile ?? "coach") as StaffProfile,
    responsibilities: member?.responsibilities ?? "",
    user_id: member?.user_id ?? "",
    team_ids: member?.teams.map((t) => t.id) ?? [],
  });
  const mutation = useMutation({
    mutationFn: () => {
      const body = { ...form, email: form.email || null, phone: form.phone || null, user_id: form.user_id || null };
      return member ? adminApi.updateStaff(member.id, body) : adminApi.createStaff(body);
    },
    onSuccess: onSaved,
  });
  const errors = apiFieldErrors(mutation.error);
  const accountOptions = [
    ...(member?.user_id && member.user_email ? [{ value: member.user_id, label: member.user_email }] : []),
    ...(accounts.data?.items ?? []).map((u) => ({ value: u.id, label: u.email })),
  ];

  function submit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate();
  }

  return (
    <Modal
      open
      size="lg"
      title={member ? "Modifier le membre du staff" : "Ajouter un membre du staff"}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="staff-form" className="btn btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <span className="button-spinner" />} Enregistrer
          </button>
        </>
      }
    >
      <form id="staff-form" onSubmit={submit}>
        <FormGrid>
          <Field label="Prénom" required error={errors.first_name}><TextInput required maxLength={80} value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></Field>
          <Field label="Nom" required error={errors.last_name}><TextInput required maxLength={80} value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></Field>
          <Field label="Profil interne" required error={errors.profile}>
            <SelectInput value={form.profile} options={options(staffProfileLabels)} onChange={(e) => setForm({ ...form, profile: e.target.value as StaffProfile })} />
          </Field>
          <Field label="Compte STAFF associé" hint="Permettra l’accès au futur espace STAFF.">
            <SelectInput value={form.user_id} placeholder="Aucun compte" options={accountOptions} onChange={(e) => setForm({ ...form, user_id: e.target.value })} />
          </Field>
          <Field label="E-mail de contact" error={errors.email}><TextInput type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
          <Field label="Téléphone" error={errors.phone}><TextInput type="tel" value={form.phone} placeholder="+212 6..." onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
          <Field label="Responsabilités" wide error={errors.responsibilities}>
            <TextArea maxLength={2000} value={form.responsibilities} onChange={(e) => setForm({ ...form, responsibilities: e.target.value })} />
          </Field>
          <Field label="Équipes affectées" wide hint="Sélectionnez une ou plusieurs équipes.">
            <div className="checkbox-chips">
              {teams.map((team) => (
                <label key={team.id} className={`checkbox-chip${form.team_ids.includes(team.id) ? " checked" : ""}`}>
                  <input
                    type="checkbox"
                    checked={form.team_ids.includes(team.id)}
                    onChange={(e) =>
                      setForm({ ...form, team_ids: e.target.checked ? [...form.team_ids, team.id] : form.team_ids.filter((id) => id !== team.id) })
                    }
                  />
                  {team.name} · {team.season}
                </label>
              ))}
              {teams.length === 0 && <span className="muted-cell">Aucune équipe active.</span>}
            </div>
          </Field>
        </FormGrid>
        <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}
