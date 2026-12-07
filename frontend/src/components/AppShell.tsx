import { useState } from "react";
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
  Shield,
  Sparkles,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { navigationByRole } from "../lib/navigation";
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
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [coachOpen, setCoachOpen] = useState(false);

  if (!user) return null;

  const home = `/${user.role}`;
  const items = navigationByRole[user.role];
  const activeItem = items.find(
    (item) => location.pathname === (item.path ? `${home}/${item.path}` : home),
  );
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

        <div className="workspace-label">ESPACE DE TRAVAIL</div>
        <div className="role-switcher">
          <span className="role-switcher-icon">
            <Shield size={16} />
          </span>
          <span className="role-switcher-copy">
            <small>Connecté en tant que</small>
            <strong>{roleLabels[user.role]}</strong>
          </span>
          <ChevronDown size={15} className="role-chevron" />
        </div>

        <nav className="side-nav" aria-label="Navigation principale">
          <span className="nav-section-label">MENU PRINCIPAL</span>
          {items.map(({ label, path, icon: Icon }) => {
            const to = path ? `${home}/${path}` : home;
            return (
              <NavLink
                key={to}
                to={to}
                end={!path}
                title={collapsed ? label : undefined}
                className={({ isActive }) => `nav-link${isActive ? " nav-link-active" : ""}`}
                onClick={() => setMobileOpen(false)}
              >
                <Icon size={18} strokeWidth={1.9} />
                <span>{label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="sidebar-bottom">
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
                  <p>Aucune notification pour le moment.</p>
                  <small>Les alertes de performance apparaîtront ici.</small>
                </div>
              )}
            </div>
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
                <span className="avatar">{initials(user.email)}</span>
                <span className="profile-trigger-copy">
                  <strong>{displayName(user)}</strong>
                  <small>{roleLabels[user.role]}</small>
                </span>
                <ChevronDown size={15} />
              </button>
              {profileOpen && (
                <div className="popover profile-popover">
                  <div className="profile-popover-user">
                    <span className="avatar avatar-large">{initials(user.email)}</span>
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
                  <button
                    className="signout-button"
                    onClick={() => {
                      setProfileOpen(false);
                      signOut();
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
          <Outlet />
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
          <p>Votre assistant IA sera disponible lorsque le module de coaching sera activé.</p>
          <div className="coach-coming-soon">Bientôt disponible</div>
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
