import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  ChevronDown,
  ChevronLeft,
  CircleUserRound,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Shield,
  Sparkles,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { PageErrorBoundary } from "./ErrorBoundary";
import { PlayerNotificationBell } from "./player/NotificationBell";
import { StaffNotificationBell } from "./staff/StaffNotificationBell";
import { staffApi } from "../lib/staffApi";
import { filterSections, navigationByRole } from "../lib/navigation";
import { displayName, initials, roleLabels as accountRoleLabels } from "../lib/format";
import type { UserRole } from "../types";

const roleLabels: Record<UserRole, string> = {
  admin: "Administrateur",
  staff: "Staff technique",
  player: "Espace joueur",
};

export function AppShell() {
  const { user, signOut } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [coachOpen, setCoachOpen] = useState(false);
  // Espace STAFF : menus filtres selon le profil (modules renvoyes par le serveur).
  const staffContext = useQuery({ queryKey: ["staff", "me"], queryFn: staffApi.me, enabled: user?.role === "staff", staleTime: 60_000 });

  if (!user) return null;

  const home = `/${user.role}`;
  const sections =
    user.role === "staff" ? filterSections(navigationByRole.staff, staffContext.data?.modules ?? null) : navigationByRole[user.role];
  const items = sections.flatMap((section) => section.items);
  // Element actif : correspondance exacte, sinon prefixe (pages de detail, ex. /admin/joueurs/:id).
  const activeItem =
    items.find((item) => location.pathname === (item.path ? `${home}/${item.path}` : home)) ??
    items.find((item) => item.path && location.pathname.startsWith(`${home}/${item.path}/`));
  const roleTitle = user.role === "staff" && staffContext.data ? staffContext.data.member.profile_label : roleLabels[user.role];
  const pageTitle =
    activeItem?.label ??
    (location.pathname === `${home}/profil` ? "Mon profil" : "Espace de travail");

  return (
    <div className={`app-layout${collapsed ? " sidebar-collapsed" : ""}`}>
      {mobileOpen && (
        <button
          className="mobile-backdrop"
          aria-label="Fermer le menu"
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside className={`sidebar${mobileOpen ? " sidebar-mobile-open" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark">
            <Activity size={21} strokeWidth={2.5} />
          </div>
          <div className="brand-copy">
            <strong>FootPerf<span> AI</span></strong>
            <small>PERFORMANCE PLATFORM</small>
          </div>
          <button
            className="icon-button sidebar-mobile-close"
            aria-label="Fermer le menu"
            onClick={() => setMobileOpen(false)}
          >
            <X size={19} />
          </button>
        </div>

        {user.role !== "staff" && <div className="workspace-label">ESPACE DE TRAVAIL</div>}
        <div className="role-switcher">
          <span className="role-switcher-icon">
            <Shield size={16} />
          </span>
          <span className="role-switcher-copy">
            <small>Connecté en tant que</small>
            <strong>{roleTitle}</strong>
          </span>
          <ChevronDown size={15} className="role-chevron" />
        </div>

        <nav className="side-nav" aria-label="Navigation principale">
          {sections.map((section) => (
            <div className="nav-section" key={section.title}>
              <span className="nav-section-label">{section.title}</span>
              {section.items.map(({ label, path, icon: Icon, soon }) => {
                const to = path ? `${home}/${path}` : home;
                return (
                  <NavLink
                    key={to}
                    to={to}
                    end={!path}
                    title={collapsed ? label : undefined}
                    className={({ isActive }) => `nav-link${isActive ? " nav-link-active" : ""}${soon ? " nav-link-soon" : ""}`}
                    onClick={() => setMobileOpen(false)}
                  >
                    <Icon size={17} strokeWidth={1.9} />
                    <span>{label}</span>
                    {soon && <em className="nav-soon">Bientôt</em>}
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-bottom">
          {user.role !== "admin" && (
            <button type="button" className="nav-link sidebar-logout" onClick={() => void signOut()}>
              <LogOut size={17} strokeWidth={1.9} />
              <span>Déconnexion</span>
            </button>
          )}
          <div className="sidebar-footnote">
            <span className="online-indicator" />
            <span>Plateforme opérationnelle</span>
          </div>
          <div className="sidebar-version">FOOTPERF AI <span>·</span> VERSION 0.1</div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="icon-button mobile-menu-button"
              aria-label="Ouvrir le menu"
              onClick={() => setMobileOpen(true)}
            >
              <Menu size={20} />
            </button>
            <button
              className="icon-button sidebar-toggle"
              aria-label={collapsed ? "Développer la barre latérale" : "Réduire la barre latérale"}
              onClick={() => setCollapsed((value) => !value)}
            >
              {collapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}
            </button>
            <span className="topbar-divider" />
            <div className="breadcrumb">
              <span>FootPerf AI</span>
              <ChevronLeft size={14} className="breadcrumb-chevron" />
              <strong>{pageTitle}</strong>
            </div>
          </div>

          <div className="topbar-actions">
            <div className="topbar-date">
              <span className="online-indicator" />
              Environnement local
            </div>
            {user.role === "player" ? (
              <PlayerNotificationBell
                open={notificationsOpen}
                onToggle={() => {
                  setNotificationsOpen((value) => !value);
                  setProfileOpen(false);
                }}
                onClose={() => setNotificationsOpen(false)}
              />
            ) : user.role === "staff" ? (
              <StaffNotificationBell
                open={notificationsOpen}
                onToggle={() => {
                  setNotificationsOpen((value) => !value);
                  setProfileOpen(false);
                }}
                onClose={() => setNotificationsOpen(false)}
              />
            ) : (
              <div className="popover-anchor">
                <button
                  className={`icon-button notification-button${notificationsOpen ? " is-open" : ""}`}
                  aria-label="Notifications"
                  aria-expanded={notificationsOpen}
                  onClick={() => {
                    setNotificationsOpen((value) => !value);
                    setProfileOpen(false);
                  }}
                >
                  <Bell size={19} />
                </button>
                {notificationsOpen && (
                  <div className="popover notification-popover">
                    <div className="popover-heading">Notifications</div>
                    <p>Aucune notification.</p>
                    <small>Le module d’alertes n’est pas encore disponible dans cette version.</small>
                  </div>
                )}
              </div>
            )}
            <span className="topbar-divider profile-divider" />
            <div className="popover-anchor">
              <button
                className="profile-trigger"
                aria-expanded={profileOpen}
                onClick={() => {
                  setProfileOpen((value) => !value);
                  setNotificationsOpen(false);
                }}
              >
                <span className="avatar">{initials(displayName(user))}</span>
                <span className="profile-trigger-copy">
                  <strong>{displayName(user)}</strong>
                  <small>{roleTitle}</small>
                </span>
                <ChevronDown size={15} />
              </button>
              {profileOpen && (
                <div className="popover profile-popover">
                  <div className="profile-popover-user">
                    <span className="avatar avatar-large">{initials(displayName(user))}</span>
                    <div>
                      <strong>{displayName(user)}</strong>
                      <small>{user.email}</small>
                    </div>
                  </div>
                  <div className="profile-role">{accountRoleLabels[user.role]}</div>
                  <Link
                    className="profile-menu-link"
                    to={`${home}/profil`}
                    onClick={() => setProfileOpen(false)}
                  >
                    <CircleUserRound size={16} />
                    Mon profil
                  </Link>
                  {(user.role === "admin" || user.role === "player" || user.role === "staff") && (
                    <Link className="profile-menu-link" to={`${home}/parametres`} onClick={() => setProfileOpen(false)}>
                      <Settings size={16} />
                      Paramètres du compte
                    </Link>
                  )}
                  <button
                    className="signout-button"
                    onClick={() => {
                      setProfileOpen(false);
                      void signOut();
                    }}
                  >
                    <LogOut size={16} />
                    Se déconnecter
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="page-content">
          <PageErrorBoundary key={location.pathname}>
            <Outlet />
          </PageErrorBoundary>
        </main>
      </div>

      {coachOpen && (
        <div className="coach-panel">
          <div className="coach-panel-heading">
            <span className="coach-icon"><Sparkles size={17} /></span>
            <div><strong>Coach Assistant</strong><small>Assistant de performance</small></div>
            <button className="icon-button" aria-label="Fermer" onClick={() => setCoachOpen(false)}>
              <X size={17} />
            </button>
          </div>
          {user.role === "player" ? (
            <>
              <p>Le Coach Assistant répondra à vos questions sur vos propres données (statistiques, charge, bien-être). Il sera intégré dans le bloc IA : aucune réponse n’est simulée pour le moment.</p>
              <button
                type="button"
                className="btn btn-ghost coach-panel-link"
                onClick={() => {
                  setCoachOpen(false);
                  navigate("/player/assistant");
                }}
              >
                Voir le périmètre préparé
              </button>
            </>
          ) : user.role === "staff" ? (
            <>
              <p>Le Coach Assistant répondra à partir des seules données autorisées par votre profil et vos équipes affectées. Il sera connecté dans le bloc IA : aucune réponse n’est simulée pour le moment.</p>
              <button
                type="button"
                className="btn btn-ghost coach-panel-link"
                onClick={() => {
                  setCoachOpen(false);
                  navigate("/staff/assistant");
                }}
              >
                Voir le périmètre préparé
              </button>
            </>
          ) : (
            <>
              <p>Votre assistant IA sera disponible lorsque le module de coaching sera activé.</p>
              <div className="coach-coming-soon">Bientôt disponible</div>
            </>
          )}
        </div>
      )}
      <button
        className="coach-fab"
        aria-label="Ouvrir Coach Assistant"
        aria-expanded={coachOpen}
        onClick={() => setCoachOpen((value) => !value)}
      >
        {coachOpen ? <X size={20} /> : <Sparkles size={20} />}
        <span>Coach Assistant</span>
      </button>
    </div>
  );
}
