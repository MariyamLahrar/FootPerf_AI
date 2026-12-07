import { lazy, Suspense } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowUpRight,
  CircleUserRound,
  Shield,
  Users,
  UsersRound,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { EmptyState } from "../components/ui/EmptyState";
import { fetchDashboard } from "../lib/api";
import { RoleBadge } from "../components/ui/RoleBadge";
import { displayName, formatDate, initials } from "../lib/format";
import type { AdminKpis, User, UserRole } from "../types";
import { Link } from "react-router-dom";
import { LoadingScreen } from "../components/ui/LoadingScreen";

const AdminAccountsChart = lazy(() =>
  import("../components/AdminAccountsChart").then((module) => ({
    default: module.AdminAccountsChart,
  })),
);

const roleTitles: Record<UserRole, string> = {
  admin: "Vue d’ensemble",
  staff: "Votre espace technique",
  player: "Votre espace joueur",
};

const roleSubtitles: Record<UserRole, string> = {
  admin: "Pilotez les accès et gardez une vue claire sur votre plateforme.",
  staff: "Les informations de vos équipes seront réunies dans cet espace.",
  player: "Retrouvez bientôt vos performances et votre suivi personnel ici.",
};

const adminCards = [
  { key: "total_users", title: "Comptes utilisateurs", icon: Users, tone: "green" },
  { key: "players", title: "Joueurs", icon: UsersRound, tone: "blue" },
  { key: "staff", title: "Membres du staff", icon: Shield, tone: "violet" },
  { key: "admins", title: "Administrateurs", icon: CircleUserRound, tone: "amber" },
] as const;

export function DashboardPage() {
  const { user } = useAuth();
  const role = user?.role ?? "player";
  const dashboard = useQuery({
    queryKey: ["dashboard", role],
    queryFn: () => fetchDashboard(role),
  });

  if (dashboard.isLoading) return <LoadingScreen label="Chargement du tableau de bord" />;

  return (
    <div className="dashboard-page">
      <div className="page-heading-row">
        <div>
          <div className="page-eyebrow"><span className="eyebrow-mark" /> ESPACE {role.toUpperCase()}</div>
          <h1>{roleTitles[role]}</h1>
          <p>{roleSubtitles[role]}</p>
        </div>
        <div className="page-heading-actions">
          <span className="date-chip"><Activity size={15} /> Synchronisé avec l’API</span>
        </div>
      </div>

      {dashboard.isError ? (
        <div className="error-card" role="alert">
          <strong>Impossible de charger ce tableau de bord.</strong>
          <span>Vérifiez que l’API FootPerf AI est démarrée, puis réessayez.</span>
          <button className="text-button" onClick={() => void dashboard.refetch()}>Réessayer</button>
        </div>
      ) : dashboard.data?.role === "admin" ? (
        <AdminDashboard kpis={dashboard.data.kpis} recentUsers={dashboard.data.recent_users} />
      ) : (
        <section className="panel-card role-empty-card">
          <div className={`role-empty-illustration ${role}`}>
            {role === "staff" ? <UsersRound size={25} /> : <Activity size={25} />}
          </div>
          <span className="section-overline">VOTRE ESPACE PERSONNEL</span>
          <h2>{role === "staff" ? "Prêt pour le suivi de vos équipes" : "Votre parcours commence ici"}</h2>
          <p>{dashboard.data?.empty_message ?? "Aucune donnée sportive n’est encore disponible pour votre compte."}</p>
          <div className="empty-state-inline">
            <span className="empty-state-dot" />
            Vos données apparaîtront ici dès que les modules sportifs seront alimentés.
          </div>
        </section>
      )}
    </div>
  );
}

function AdminDashboard({ kpis, recentUsers }: { kpis: AdminKpis; recentUsers: User[] }) {
  return (
    <div className="dashboard-content">
      <div className="section-heading">
        <div>
          <h2>Vue globale</h2>
          <p>Indicateurs calculés à partir des comptes enregistrés.</p>
        </div>
        <span className="live-tag"><i /> DONNÉES RÉELLES</span>
      </div>

      <div className="kpi-grid">
        {adminCards.map(({ key, title, icon: Icon, tone }) => (
          <article className="kpi-card" key={key}>
            <div className={`kpi-icon ${tone}`}><Icon size={19} strokeWidth={1.9} /></div>
            <span className="kpi-label">{title}</span>
            <strong className="kpi-value">{kpis[key]}</strong>
            <span className="kpi-footnote">
              {key === "total_users" ? `${kpis.active_users} compte(s) actif(s)` : "Dans votre plateforme"}
            </span>
            <ArrowUpRight size={16} className="kpi-corner-icon" />
          </article>
        ))}
      </div>

      <div className="dashboard-grid">
        <section className="panel-card chart-card">
          <div className="panel-heading">
            <div>
              <h3>Répartition des comptes</h3>
              <p>Utilisateurs par rôle d’accès</p>
            </div>
            <button className="subtle-icon-button" aria-label="Graphique interactif" title="Survolez le graphique">
              <Activity size={17} />
            </button>
          </div>
          <Suspense fallback={<div className="chart-loading">Chargement du graphique…</div>}>
            <AdminAccountsChart kpis={kpis} />
          </Suspense>
        </section>

        <section className="panel-card activity-card">
          <div className="panel-heading">
            <div>
              <h3>Derniers comptes créés</h3>
              <p>Inscriptions les plus récentes</p>
            </div>
            <Link to="/admin/utilisateurs" className="panel-link">Tout voir</Link>
          </div>
          {recentUsers.length === 0 ? (
            <div className="activity-empty">
              <EmptyState
                compact
                title="Aucun compte enregistré"
                description="Les comptes créés apparaîtront ici."
              />
            </div>
          ) : (
            <ul className="recent-list">
              {recentUsers.map((account) => (
                <li key={account.id}>
                  <span className="avatar">{initials(account.email)}</span>
                  <div>
                    <strong>{displayName(account)}</strong>
                    <small>{formatDate(account.created_at)}</small>
                  </div>
                  <RoleBadge role={account.role} />
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
