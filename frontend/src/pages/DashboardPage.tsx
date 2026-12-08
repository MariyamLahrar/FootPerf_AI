import { useQuery } from "@tanstack/react-query";
import { Activity, UsersRound } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { LoadingScreen } from "../components/ui/LoadingScreen";
import { fetchDashboard } from "../lib/api";

/** Tableau de bord des espaces STAFF et PLAYER (encore en preparation). */
export function DashboardPage() {
  const { user } = useAuth();
  const role = user?.role === "staff" ? "staff" : "player";
  const dashboard = useQuery({ queryKey: ["dashboard", role], queryFn: () => fetchDashboard(role) });

  if (dashboard.isLoading) return <LoadingScreen label="Chargement du tableau de bord" />;

  return (
    <div className="dashboard-page">
      <div className="page-heading-row">
        <div>
          <div className="page-eyebrow"><span className="eyebrow-mark" /> ESPACE {role.toUpperCase()}</div>
          <h1>{role === "staff" ? "Votre espace technique" : "Votre espace joueur"}</h1>
          <p>{role === "staff" ? "Les informations de vos équipes seront réunies dans cet espace." : "Retrouvez bientôt vos performances et votre suivi personnel ici."}</p>
        </div>
      </div>

      {dashboard.isError ? (
        <div className="error-card" role="alert">
          <strong>Impossible de charger ce tableau de bord.</strong>
          <span>Vérifiez que l’API FootPerf AI est démarrée, puis réessayez.</span>
          <button className="text-button" onClick={() => void dashboard.refetch()}>Réessayer</button>
        </div>
      ) : (
        <section className="panel-card role-empty-card">
          <div className={`role-empty-illustration ${role}`}>{role === "staff" ? <UsersRound size={25} /> : <Activity size={25} />}</div>
          <span className="section-overline">VOTRE ESPACE PERSONNEL</span>
          <h2>{role === "staff" ? "Prêt pour le suivi de vos équipes" : "Votre parcours commence ici"}</h2>
          <p>{dashboard.data?.empty_message ?? "Aucune donnée sportive n’est encore disponible pour votre compte."}</p>
          <div className="empty-state-inline">
            <span className="empty-state-dot" />
            Cet espace sera développé dans une prochaine étape du projet.
          </div>
        </section>
      )}
    </div>
  );
}
