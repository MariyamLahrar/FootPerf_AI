import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, Eye, KeyRound, Pencil, Plus, Power, Search, ShieldCheck } from "lucide-react";
import { useAuth } from "../../auth/AuthContext";
import { Avatar } from "../../components/ui/Avatar";
import { Badge } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextInput } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { Pagination } from "../../components/ui/Pagination";
import { QueryState } from "../../components/ui/QueryState";
import { RoleBadge, StatusBadge } from "../../components/ui/RoleBadge";
import { useToast } from "../../components/ui/Toast";
import { useDebounce } from "../../hooks/useDebounce";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { displayName, formatDate, formatDateTime, options, roleLabels } from "../../lib/format";
import type { User, UserRole } from "../../types";

const PAGE_SIZE = 10;

type Confirmation = { kind: "toggle" | "reset"; user: User } | null;

export function UsersPage() {
  const { user: me } = useAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<User | "new" | null>(null);
  const [viewing, setViewing] = useState<string | null>(null);
  const [confirmation, setConfirmation] = useState<Confirmation>(null);
  const [secret, setSecret] = useState<{ email: string; password: string; created: boolean } | null>(null);
  const debouncedSearch = useDebounce(search);

  const query = useQuery({
    queryKey: ["users", debouncedSearch, role, status, page],
    queryFn: () => adminApi.users({ search: debouncedSearch, role, status, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["users"] });

  const actionMutation = useMutation({
    mutationFn: async (action: NonNullable<Confirmation>) =>
      action.kind === "toggle"
        ? adminApi.updateUser(action.user.id, { is_active: !action.user.is_active })
        : adminApi.resetPassword(action.user.id),
    onSuccess: (result, action) => {
      setConfirmation(null);
      void refresh();
      void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
      if (action.kind === "reset" && "temporary_password" in result) {
        setSecret({ email: action.user.email, password: result.temporary_password, created: false });
        toast.success("Mot de passe réinitialisé. Les sessions du compte ont été fermées.");
      } else {
        toast.success(action.user.is_active ? "Compte désactivé." : "Compte réactivé.");
      }
    },
    onError: (error) => {
      setConfirmation(null);
      toast.error(apiErrorMessage(error));
    },
  });

  const filtersActive = Boolean(search || role || status);

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="ADMINISTRATION"
        title="Utilisateurs"
        description="Créez les accès, attribuez les rôles et sécurisez les comptes de la plateforme."
        actions={
          <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>
            <Plus size={16} /> Nouveau compte
          </button>
        }
      />

      <section className="panel-card table-card">
        <div className="filter-bar">
          <label className="search-input">
            <Search size={16} />
            <input
              type="search"
              placeholder="Rechercher par nom ou e-mail"
              value={search}
              aria-label="Rechercher un compte"
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
            />
          </label>
          <SelectInput
            aria-label="Filtrer par rôle"
            value={role}
            placeholder="Tous les rôles"
            options={options(roleLabels)}
            onChange={(event) => {
              setRole(event.target.value);
              setPage(1);
            }}
          />
          <SelectInput
            aria-label="Filtrer par statut"
            value={status}
            placeholder="Tous les statuts"
            options={[
              { value: "active", label: "Actifs" },
              { value: "inactive", label: "Désactivés" },
            ]}
            onChange={(event) => {
              setStatus(event.target.value);
              setPage(1);
            }}
          />
          {filtersActive && (
            <button
              type="button"
              className="text-button"
              onClick={() => {
                setSearch("");
                setRole("");
                setStatus("");
                setPage(1);
              }}
            >
              Réinitialiser
            </button>
          )}
        </div>

        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement des comptes">
          {query.data && query.data.items.length === 0 ? (
            <div className="table-empty">
              <EmptyState
                title={filtersActive ? "Aucun résultat" : "Aucun compte"}
                description={filtersActive ? "Aucun compte ne correspond à ces filtres." : "Créez le premier compte de la plateforme."}
              />
            </div>
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Utilisateur</th>
                    <th>Rôle</th>
                    <th>Statut</th>
                    <th>Dernière connexion</th>
                    <th>Créé le</th>
                    <th className="actions-col">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {query.data?.items.map((account) => {
                    const isMe = account.id === me?.id;
                    return (
                      <tr key={account.id}>
                        <td>
                          <div className="user-cell">
                            <Avatar name={displayName(account)} />
                            <div>
                              <strong>
                                {displayName(account)} {isMe && <Badge tone="green">Vous</Badge>}
                              </strong>
                              <small>{account.email}</small>
                            </div>
                          </div>
                        </td>
                        <td>
                          <div className="cell-stack">
                            <RoleBadge role={account.role} />
                            {account.role === "staff" && (
                              <small className="muted-cell">{account.staff_profile_label ?? "Profil STAFF non associé"}{account.staff_teams?.length ? ` · ${account.staff_teams.join(", ")}` : account.staff_profile_label ? " · aucune équipe" : ""}</small>
                            )}
                          </div>
                        </td>
                        <td>
                          <div className="cell-stack">
                            <StatusBadge active={account.is_active} />
                            {account.must_change_password && <small className="muted-cell">Mot de passe temporaire</small>}
                          </div>
                        </td>
                        <td className="muted-cell">{account.last_login_at ? formatDateTime(account.last_login_at) : "Jamais"}</td>
                        <td className="muted-cell">{formatDate(account.created_at)}</td>
                        <td>
                          <div className="row-actions">
                            <button type="button" className="icon-button" title="Consulter" aria-label={`Consulter ${account.email}`} onClick={() => setViewing(account.id)}>
                              <Eye size={16} />
                            </button>
                            <button type="button" className="icon-button" title="Modifier" aria-label={`Modifier ${account.email}`} onClick={() => setEditing(account)}>
                              <Pencil size={16} />
                            </button>
                            <button type="button" className="icon-button" title="Réinitialiser le mot de passe" aria-label={`Réinitialiser le mot de passe de ${account.email}`} onClick={() => setConfirmation({ kind: "reset", user: account })}>
                              <KeyRound size={16} />
                            </button>
                            <button
                              type="button"
                              className={`icon-button${account.is_active ? " danger" : ""}`}
                              title={isMe ? "Vous ne pouvez pas désactiver votre propre compte" : account.is_active ? "Désactiver" : "Réactiver"}
                              aria-label={`${account.is_active ? "Désactiver" : "Réactiver"} ${account.email}`}
                              disabled={isMe}
                              onClick={() => setConfirmation({ kind: "toggle", user: account })}
                            >
                              <Power size={16} />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          {query.data && <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />}
        </QueryState>
      </section>

      {editing && (
        <UserFormModal
          user={editing === "new" ? null : editing}
          isMe={editing !== "new" && editing.id === me?.id}
          onClose={() => setEditing(null)}
          onSaved={(result) => {
            setEditing(null);
            void refresh();
            if (result.temporary_password) {
              setSecret({ email: result.user.email, password: result.temporary_password, created: true });
              toast.success("Compte créé.");
            } else {
              toast.success("Compte mis à jour.");
            }
          }}
        />
      )}

      {viewing && <UserDetailModal id={viewing} onClose={() => setViewing(null)} />}

      <ConfirmDialog
        open={Boolean(confirmation)}
        title={
          confirmation?.kind === "reset"
            ? "Réinitialiser le mot de passe ?"
            : confirmation?.user.is_active
              ? "Désactiver ce compte ?"
              : "Réactiver ce compte ?"
        }
        message={
          confirmation?.kind === "reset"
            ? `Un mot de passe temporaire sera généré pour ${confirmation.user.email}. Toutes ses sessions seront fermées et il devra choisir un nouveau mot de passe.`
            : confirmation?.user.is_active
              ? `${confirmation.user.email} ne pourra plus se connecter et ses sessions en cours seront fermées.`
              : `${confirmation?.user.email} pourra de nouveau se connecter.`
        }
        confirmLabel={confirmation?.kind === "reset" ? "Réinitialiser" : confirmation?.user.is_active ? "Désactiver" : "Réactiver"}
        tone={confirmation?.kind === "toggle" && !confirmation.user.is_active ? "primary" : "danger"}
        pending={actionMutation.isPending}
        onClose={() => setConfirmation(null)}
        onConfirm={() => confirmation && actionMutation.mutate(confirmation)}
      />

      <Modal
        open={Boolean(secret)}
        title={secret?.created ? "Compte créé" : "Mot de passe réinitialisé"}
        description="Transmettez ce mot de passe temporaire à l’utilisateur par un canal sûr. Il ne sera plus affiché."
        size="sm"
        onClose={() => setSecret(null)}
        footer={<button type="button" className="btn btn-primary" onClick={() => setSecret(null)}>J’ai transmis le mot de passe</button>}
      >
        <div className="secret-box">
          <span className="field-label">{secret?.email}</span>
          <div className="secret-value">
            <code>{secret?.password}</code>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => {
                void navigator.clipboard?.writeText(secret?.password ?? "");
                toast.success("Mot de passe copié.");
              }}
            >
              <Copy size={14} /> Copier
            </button>
          </div>
          <p className="field-hint">
            <ShieldCheck size={14} /> L’utilisateur devra définir son propre mot de passe à la première connexion.
          </p>
        </div>
      </Modal>
    </div>
  );
}

function UserFormModal({
  user,
  isMe,
  onClose,
  onSaved,
}: {
  user: User | null;
  isMe: boolean;
  onClose: () => void;
  onSaved: (result: { user: User; temporary_password?: string }) => void;
}) {
  const [form, setForm] = useState({
    email: user?.email ?? "",
    first_name: user?.first_name ?? "",
    last_name: user?.last_name ?? "",
    role: (user?.role ?? "staff") as UserRole,
  });
  const mutation = useMutation({
    mutationFn: async () => {
      if (user) return { user: await adminApi.updateUser(user.id, form) };
      return adminApi.createUser(form);
    },
    onSuccess: onSaved,
  });
  const fieldErrors = apiFieldErrors(mutation.error);

  function submit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate();
  }

  return (
    <Modal
      open
      title={user ? "Modifier le compte" : "Nouveau compte"}
      description={user ? user.email : "Un mot de passe temporaire sera généré automatiquement."}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="user-form" className="btn btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <span className="button-spinner" />} {user ? "Enregistrer" : "Créer le compte"}
          </button>
        </>
      }
    >
      <form id="user-form" onSubmit={submit}>
        <FormGrid>
          <Field label="Prénom" error={fieldErrors.first_name}>
            <TextInput value={form.first_name} maxLength={80} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
          </Field>
          <Field label="Nom" error={fieldErrors.last_name}>
            <TextInput value={form.last_name} maxLength={80} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
          </Field>
          <Field label="Adresse e-mail" required wide error={fieldErrors.email}>
            <TextInput type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </Field>
          <Field label="Rôle" required wide hint={isMe ? "Vous ne pouvez pas modifier votre propre rôle." : "Le rôle détermine l’espace accessible."}>
            <SelectInput
              value={form.role}
              disabled={isMe}
              options={options(roleLabels)}
              onChange={(e) => setForm({ ...form, role: e.target.value as UserRole })}
            />
          </Field>
          {user?.role === "staff" && (
            <div className="field field-wide form-info">
              <span className="field-label">Profil STAFF</span>
              <p>
                {user.staff_profile_label ? <><strong>{user.staff_profile_label}</strong> · {user.staff_teams?.length ? user.staff_teams.join(", ") : "aucune équipe affectée"}</> : "Aucun profil STAFF associé : ce compte n’accède à aucune donnée d’équipe."}
                {user.staff_member_id && <> — <Link to={`/admin/staff?modifier=${user.staff_member_id}`}>modifier le sous-rôle et les affectations</Link></>}
              </p>
              <small className="field-hint">Le sous-rôle et les équipes se gèrent dans la page Staff ; les permissions sont recalculées à chaque requête.</small>
            </div>
          )}
        </FormGrid>
        <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}

function UserDetailModal({ id, onClose }: { id: string; onClose: () => void }) {
  const query = useQuery({ queryKey: ["user", id], queryFn: () => adminApi.user(id) });
  const user = query.data;
  return (
    <Modal open title="Fiche du compte" onClose={onClose} size="sm">
      <QueryState isLoading={query.isLoading} error={query.error}>
        {user && (
          <div className="detail-sheet">
            <div className="detail-sheet-head">
              <Avatar name={displayName(user)} size="lg" />
              <div>
                <h3>{displayName(user)}</h3>
                <p>{user.email}</p>
              </div>
            </div>
            <dl className="detail-list">
              <div><dt>Rôle</dt><dd><RoleBadge role={user.role} /></dd></div>
              {user.role === "staff" && (
                <>
                  <div><dt>Sous-rôle STAFF</dt><dd>{user.staff_profile_label ?? "Aucun profil STAFF associé (aucun accès aux données d’équipe)"}</dd></div>
                  <div><dt>Équipes affectées</dt><dd>{user.staff_teams?.length ? user.staff_teams.join(", ") : "Aucune (aucune donnée d’équipe accessible)"}</dd></div>
                  {user.staff_member_id && (
                    <div><dt>Gestion</dt><dd><Link to={`/admin/staff?modifier=${user.staff_member_id}`} onClick={onClose}>Modifier le sous-rôle et les affectations</Link></dd></div>
                  )}
                </>
              )}
              <div><dt>Statut</dt><dd><StatusBadge active={user.is_active} /></dd></div>
              <div><dt>Mot de passe</dt><dd>{user.must_change_password ? "Temporaire (à changer)" : "Personnel"}</dd></div>
              <div><dt>Profil sportif associé</dt><dd>{user.linked_profile_name ? `${user.linked_profile_name} (${user.linked_profile === "player" ? "joueur" : "staff"})` : "Aucun"}</dd></div>
              <div><dt>Dernière connexion</dt><dd>{user.last_login_at ? formatDateTime(user.last_login_at) : "Jamais"}</dd></div>
              <div><dt>Créé le</dt><dd>{formatDateTime(user.created_at)}</dd></div>
              <div><dt>Dernière modification</dt><dd>{formatDateTime(user.updated_at)}</dd></div>
            </dl>
          </div>
        )}
      </QueryState>
    </Modal>
  );
}
