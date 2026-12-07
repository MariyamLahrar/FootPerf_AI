import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Database, Search } from "lucide-react";
import { EmptyState } from "../components/ui/EmptyState";
import { LoadingScreen } from "../components/ui/LoadingScreen";
import { PageHeader } from "../components/ui/PageHeader";
import { RoleBadge, StatusBadge } from "../components/ui/RoleBadge";
import { fetchUsers } from "../lib/api";
import { displayName, formatDate, initials } from "../lib/format";
import type { UserRole } from "../types";

interface UsersPageProps {
  role?: UserRole;
  title: string;
  description: string;
}

export function UsersPage({ role, title, description }: UsersPageProps) {
  const [search, setSearch] = useState("");
  const usersQuery = useQuery({
    queryKey: ["users", role ?? "all"],
    queryFn: () => fetchUsers(role),
  });

  const users = useMemo(() => {
    const term = search.trim().toLowerCase();
    const list = usersQuery.data ?? [];
    return term ? list.filter((user) => user.email.includes(term)) : list;
  }, [usersQuery.data, search]);

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="ESPACE ADMIN"
        title={title}
        description={description}
        actions={
          <span className="date-chip"><Database size={15} /> Données PostgreSQL</span>
        }
      />

      <section className="panel-card table-card">
        <div className="table-toolbar">
          <div>
            <h3>Comptes</h3>
            <p>{usersQuery.data ? `${usersQuery.data.length} compte(s) enregistré(s)` : "—"}</p>
          </div>
          <label className="search-input">
            <Search size={16} />
            <input
              type="search"
              placeholder="Rechercher par e-mail"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              aria-label="Rechercher un compte"
            />
          </label>
        </div>

        {usersQuery.isLoading ? (
          <LoadingScreen label="Chargement des comptes" />
        ) : usersQuery.isError ? (
          <div className="error-card" role="alert">
            <strong>Impossible de charger les comptes.</strong>
            <button className="text-button" onClick={() => void usersQuery.refetch()}>Réessayer</button>
          </div>
        ) : users.length === 0 ? (
          <div className="table-empty">
            <EmptyState
              title={search ? "Aucun résultat" : "Aucun compte pour le moment"}
              description={
                search
                  ? "Aucun compte ne correspond à cette recherche."
                  : "Les comptes créés via la commande d’administration apparaîtront ici."
              }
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
                  <th>Créé le</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={user.id}>
                    <td>
                      <div className="user-cell">
                        <span className="avatar">{initials(user.email)}</span>
                        <div>
                          <strong>{displayName(user)}</strong>
                          <small>{user.email}</small>
                        </div>
                      </div>
                    </td>
                    <td><RoleBadge role={user.role} /></td>
                    <td><StatusBadge active={user.is_active} /></td>
                    <td className="muted-cell">{formatDate(user.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
