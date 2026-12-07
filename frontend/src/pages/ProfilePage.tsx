import { CalendarDays, Fingerprint, Mail, ShieldCheck } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { RoleBadge, StatusBadge } from "../components/ui/RoleBadge";
import { displayName, formatDateTime, initials } from "../lib/format";

export function ProfilePage() {
  const { user } = useAuth();
  if (!user) return null;

  const details = [
    { icon: Mail, label: "Adresse e-mail", value: user.email },
    { icon: ShieldCheck, label: "Rôle d’accès", value: <RoleBadge role={user.role} /> },
    { icon: CalendarDays, label: "Compte créé le", value: formatDateTime(user.created_at) },
    { icon: Fingerprint, label: "Identifiant", value: <code>{user.id}</code> },
  ];

  return (
    <div className="module-page">
      <PageHeader
        eyebrow={`ESPACE ${user.role.toUpperCase()}`}
        title="Mon profil"
        description="Informations de votre compte, issues de la base de données."
      />
      <div className="profile-grid">
        <section className="panel-card profile-card">
          <span className="avatar profile-avatar">{initials(user.email)}</span>
          <h2>{displayName(user)}</h2>
          <p>{user.email}</p>
          <StatusBadge active={user.is_active} />
        </section>
        <section className="panel-card profile-details">
          <div className="panel-heading">
            <div>
              <h3>Informations du compte</h3>
              <p>Données synchronisées avec l’API</p>
            </div>
          </div>
          <dl>
            {details.map(({ icon: Icon, label, value }) => (
              <div key={label} className="profile-detail-row">
                <dt><Icon size={16} /> {label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          {user.role === "player" && (
            <div className="profile-sport-empty">
              <EmptyState
                compact
                title="Profil sportif non renseigné"
                description="Poste, équipe et caractéristiques physiques apparaîtront ici une fois le module joueurs activé."
              />
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
