import { useEffect, useState, type FocusEvent, type MouseEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  ChevronDown,
  ChevronRight,
  CircleUserRound,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings,
  Shield,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { PageErrorBoundary } from "./ErrorBoundary";
import { PlayerNotificationBell } from "./player/NotificationBell";
import { StaffNotificationBell } from "./staff/StaffNotificationBell";
import { CoachAssistant } from "./shell/CoachAssistant";
import { CommandPalette } from "./shell/CommandPalette";
import { SystemStatus, systemState, useSystemHealth } from "./shell/SystemStatus";
import { staffApi } from "../lib/staffApi";
import { filterSections, navigationByRole } from "../lib/navigation";
import { displayName, initials, roleLabels as accountRoleLabels } from "../lib/format";
import { useApplyTheme, useLocalPreference, useTheme } from "../lib/theme";
import type { UserRole } from "../types";

const roleLabels: Record<UserRole, string> = {
  admin: "Administrateur",
  staff: "Staff technique",
  player: "Espace joueur",
};

export function AppShell() {
  const { user, signOut } = useAuth();
  const location = useLocation();
  const { theme, toggleTheme } = useTheme();
  useApplyTheme();
  // Preferences d'affichage conservees localement (navigateur).
  const [collapsed, setCollapsed] = useLocalPreference("sidebar.compact", false);
  const [closedSections, setClosedSections] = useLocalPreference<string[]>(`sidebar.closed.${user?.role ?? "anon"}`, []);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [coachOpen, setCoachOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [tooltip, setTooltip] = useState<{ label: string; top: number; left: number } | null>(null);
  const health = useSystemHealth();
  // Espace STAFF : menus filtres selon le profil (modules renvoyes par le serveur).
  const staffContext = useQuery({ queryKey: ["staff", "me"], queryFn: staffApi.me, enabled: user?.role === "staff", staleTime: 60_000 });

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((value) => !value);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    setTooltip(null);
  }, [location.pathname, collapsed]);

  if (!user) return null;

  const home = `/${user.role}`;
  const sections =
    user.role === "staff" ? filterSections(navigationByRole.staff, staffContext.data?.modules ?? null) : navigationByRole[user.role];
  const items = sections.flatMap((section) => section.items);
  // Element actif : correspondance exacte, sinon prefixe (pages de detail, ex. /admin/joueurs/:id).
  const exactItem = items.find((item) => location.pathname === (item.path ? `${home}/${item.path}` : home));
  const activeItem = exactItem ?? items.find((item) => item.path && location.pathname.startsWith(`${home}/${item.path}/`));
  const activeSection = sections.find((section) => activeItem && section.items.includes(activeItem));
  const roleTitle = user.role === "staff" && staffContext.data ? staffContext.data.member.profile_label : roleLabels[user.role];
  const pageTitle = activeItem?.label ?? (location.pathname === `${home}/profil` ? "Mon profil" : "Espace de travail");
  const isDetail = Boolean(activeItem && !exactItem);
  const state = systemState(health);
  const canSearchPlayers = user.role === "admin" || (user.role === "staff" && Boolean(staffContext.data?.modules.includes("players")));

  const showTip = (label: string) => (event: MouseEvent<HTMLElement> | FocusEvent<HTMLElement>) => {
    if (!collapsed || window.innerWidth <= 820) return;
    const rect = event.currentTarget.getBoundingClientRect();
    setTooltip({ label, top: rect.top + rect.height / 2, left: rect.right + 12 });
  };
  const hideTip = () => setTooltip(null);
  const toggleSection = (title: string) =>
    setClosedSections((closed) => (closed.includes(title) ? closed.filter((t) => t !== title) : [...closed, title]));

  return (
    <div className={`app-layout${collapsed ? " sidebar-collapsed" : ""}`}>
      {mobileOpen && <button className="mobile-backdrop" aria-label="Fermer le menu" onClick={() => setMobileOpen(false)} />}
      <aside className={`sidebar${mobileOpen ? " sidebar-mobile-open" : ""}`} aria-label="Barre latérale">
        <div className="brand-lockup">
          <div className="brand-mark">
            <Activity size={19} strokeWidth={2.5} />
          </div>
          <div className="brand-copy">
            <strong>FootPerf<span> AI</span></strong>
            <small>PERFORMANCE PLATFORM</small>
          </div>
          <button className="icon-button sidebar-mobile-close" aria-label="Fermer le menu" onClick={() => setMobileOpen(false)}>
            <X size={19} />
          </button>
        </div>

        <div className="role-switcher" onMouseEnter={showTip(roleTitle)} onMouseLeave={hideTip}>
          <span className="role-switcher-icon">
            <Shield size={16} />
          </span>
          <span className="role-switcher-copy">
            <small>Connecté en tant que</small>
            <strong>{roleTitle}</strong>
          </span>
        </div>

        <nav className="side-nav" aria-label="Navigation principale">
          {sections.map((section) => {
            const hasActive = section.items.includes(activeItem as never);
            const closed = closedSections.includes(section.title) && !hasActive;
            const sectionId = `nav-${section.title.replace(/\W+/g, "-").toLowerCase()}`;
            return (
              <div className={`nav-section${closed ? " is-collapsed" : ""}${hasActive ? " has-active" : ""}`} key={section.title}>
                <button
                  type="button"
                  className="nav-section-toggle"
                  aria-expanded={!closed}
                  aria-controls={sectionId}
                  onClick={() => toggleSection(section.title)}
                  title={hasActive ? "Section de la page active" : undefined}
                >
                  {section.title}
                  <ChevronDown size={13} />
                </button>
                <div className="nav-section-items" id={sectionId}>
                  <div>
                    {section.items.map(({ label, path, icon: Icon, soon }) => {
                      const to = path ? `${home}/${path}` : home;
                      return (
                        <NavLink
                          key={to}
                          to={to}
                          end={!path}
                          tabIndex={closed ? -1 : undefined}
                          aria-label={collapsed ? label : undefined}
                          className={({ isActive }) => `nav-link${isActive ? " nav-link-active" : ""}${soon ? " nav-link-soon" : ""}`}
                          onClick={() => setMobileOpen(false)}
                          onMouseEnter={showTip(soon ? `${label} (bientôt)` : label)}
                          onMouseLeave={hideTip}
                          onFocus={showTip(label)}
                          onBlur={hideTip}
                        >
                          <Icon size={17} strokeWidth={1.9} />
                          <span>{label}</span>
                          {soon && <em className="nav-soon">Bientôt</em>}
                        </NavLink>
                      );
                    })}
                  </div>
                </div>
              </div>
            );
          })}
        </nav>

        <div className="sidebar-bottom">
          <button
            type="button"
            className="nav-link sidebar-logout"
            onClick={() => void signOut()}
            onMouseEnter={showTip("Déconnexion")}
            onMouseLeave={hideTip}
          >
            <LogOut size={17} strokeWidth={1.9} />
            <span>Déconnexion</span>
          </button>
          <div className="sidebar-status" title={state.detail}>
            <span className={`online-indicator status-${state.tone}`} />
            <span>{state.label}</span>
          </div>
          <div className="sidebar-version">FOOTPERF AI <span>·</span> VERSION 0.2</div>
        </div>
      </aside>
      {tooltip && (
        <div className="nav-tooltip" role="tooltip" style={{ top: tooltip.top, left: tooltip.left }}>
          {tooltip.label}
        </div>
      )}

      <div className="main-column">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button mobile-menu-button" aria-label="Ouvrir le menu" onClick={() => setMobileOpen(true)}>
              <Menu size={20} />
            </button>
            <button
              className="icon-button sidebar-toggle"
              aria-label={collapsed ? "Développer la barre latérale" : "Réduire la barre latérale"}
              title={collapsed ? "Développer la barre latérale" : "Réduire la barre latérale"}
              onClick={() => setCollapsed((value) => !value)}
            >
              {collapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}
            </button>
            <span className="topbar-divider" />
            <nav className="breadcrumb" aria-label="Fil d’Ariane">
              <Link to={home}>FootPerf AI</Link>
              {activeSection && activeItem?.path && (
                <>
                  <ChevronRight size={13} className="breadcrumb-sep" />
                  <span>{activeSection.title.charAt(0) + activeSection.title.slice(1).toLowerCase()}</span>
                </>
              )}
              <ChevronRight size={13} className="breadcrumb-sep" />
              {isDetail && activeItem ? (
                <>
                  <Link to={`${home}/${activeItem.path}`}>{pageTitle}</Link>
                  <ChevronRight size={13} className="breadcrumb-sep" />
                  <strong aria-current="page">Détail</strong>
                </>
              ) : (
                <strong aria-current="page">{pageTitle}</strong>
              )}
            </nav>
          </div>

          <div className="topbar-actions">
            <button type="button" className="topbar-search" onClick={() => setPaletteOpen(true)} aria-label="Rechercher (Ctrl + K)">
              <Search size={15} />
              <span>Rechercher…</span>
              <kbd>Ctrl K</kbd>
            </button>
            <SystemStatus />
            <button
              type="button"
              className="icon-button theme-toggle"
              aria-label={theme === "dark" ? "Passer au thème clair" : "Passer au thème sombre"}
              title={theme === "dark" ? "Thème clair" : "Thème sombre"}
              onClick={toggleTheme}
            >
              {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
            </button>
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
                aria-label="Menu du compte"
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
                  <Link className="profile-menu-link" to={`${home}/profil`} onClick={() => setProfileOpen(false)}>
                    <CircleUserRound size={16} />
                    Mon profil
                  </Link>
                  <Link className="profile-menu-link" to={`${home}/parametres`} onClick={() => setProfileOpen(false)}>
                    <Settings size={16} />
                    Paramètres du compte
                  </Link>
                  <button type="button" className="profile-menu-link profile-menu-button" onClick={toggleTheme}>
                    {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
                    {theme === "dark" ? "Thème clair" : "Thème sombre"}
                  </button>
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

      {paletteOpen && (
        <CommandPalette role={user.role} home={home} sections={sections} canSearchPlayers={canSearchPlayers} onClose={() => setPaletteOpen(false)} />
      )}
      {coachOpen && <CoachAssistant role={user.role} profile={staffContext.data?.member.profile ?? null} onClose={() => setCoachOpen(false)} />}
      <button
        className="coach-fab"
        aria-label={coachOpen ? "Fermer Coach Assistant" : "Ouvrir Coach Assistant"}
        aria-expanded={coachOpen}
        onClick={() => setCoachOpen((value) => !value)}
      >
        {coachOpen ? <X size={20} /> : <Sparkles size={20} />}
        <span>Coach Assistant</span>
        {!coachOpen && <i className="coach-fab-dot" title="Non connecté (bloc IA)" />}
      </button>
    </div>
  );
}
