import { Navigate, useLocation } from "react-router-dom";
import { EmptyState } from "../components/ui/EmptyState";
import { useAuth } from "../auth/AuthContext";
import { isModuleAllowed } from "../lib/navigation";
import type { UserRole } from "../types";

const moduleLabels: Record<string, string> = {
  utilisateurs: "Utilisateurs",
  staff: "Staff",
  joueurs: "Joueurs",
  equipes: "Équipes",
  matchs: "Matchs",
  entrainements: "Entraînements",
  performances: "Performances",
  predictions: "Prédictions IA",
  alertes: "Alertes",
  rapports: "Rapports",
  parametres: "Paramètres",
  fatigue: "Suivi de la fatigue",
  profil: "Mon profil",
  statistiques: "Mes statistiques",
  "bien-etre": "Bien-être",
  recuperation: "Récupération",
  recommandations: "Recommandations",
};

const roleContext: Record<UserRole, string> = {
  admin: "Ce module sera disponible dans votre console d’administration.",
  staff: "Ce module sera disponible dans votre espace métier selon vos permissions.",
  player: "Ce module sera disponible dans votre espace personnel.",
};

export function ModulePage() {
  const { user } = useAuth();
  const location = useLocation();
  const sections = location.pathname.split("/").filter(Boolean);
  const section = sections[sections.length - 1] ?? "";
  const title = moduleLabels[section] ?? "Module";
  const role = user?.role ?? "player";
  if (!isModuleAllowed(role, section)) return <Navigate to={`/${role}`} replace />;

  return (
    <div className="module-page">
      <div className="page-heading-row">
        <div>
          <div className="page-eyebrow"><span className="eyebrow-mark" /> ESPACE {role.toUpperCase()}</div>
          <h1>{title}</h1>
          <p>{roleContext[role]}</p>
        </div>
      </div>
      <section className="panel-card module-empty-panel">
        <EmptyState
          title="Aucune donnée disponible pour le moment"
          description="Ce module est prêt à être connecté aux données réelles. Aucun indicateur fictif n’est affiché."
        />
        <span className="module-status"><span /> MODULE EN PRÉPARATION</span>
      </section>
    </div>
  );
}
