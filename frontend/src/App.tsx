import { lazy, Suspense, type ComponentType } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { AppShell } from "./components/AppShell";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { LoadingScreen } from "./components/ui/LoadingScreen";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import type { UserRole } from "./types";

/** Charge paresseusement un export nomme. */
function page<M extends Record<string, unknown>>(loader: () => Promise<M>, name: keyof M) {
  return lazy(() => loader().then((module) => ({ default: module[name] as ComponentType })));
}

const DashboardPage = page(() => import("./pages/DashboardPage"), "DashboardPage");
const ModulePage = page(() => import("./pages/ModulePage"), "ModulePage");
const ProfilePage = page(() => import("./pages/ProfilePage"), "ProfilePage");

const adminRoutes: [string, ReturnType<typeof page>][] = [
  ["utilisateurs", page(() => import("./pages/admin/UsersPage"), "UsersPage")],
  ["equipes", page(() => import("./pages/admin/TeamsPage"), "TeamsPage")],
  ["equipes/:id", page(() => import("./pages/admin/TeamDetailPage"), "TeamDetailPage")],
  ["staff", page(() => import("./pages/admin/StaffPage"), "StaffPage")],
  ["joueurs", page(() => import("./pages/admin/PlayersPage"), "PlayersPage")],
  ["joueurs/:id", page(() => import("./pages/admin/PlayerDetailPage"), "PlayerDetailPage")],
  ["matchs", page(() => import("./pages/admin/MatchesPage"), "MatchesPage")],
  ["matchs/:id", page(() => import("./pages/admin/MatchDetailPage"), "MatchDetailPage")],
  ["entrainements", page(() => import("./pages/admin/TrainingsPage"), "TrainingsPage")],
  ["entrainements/:id", page(() => import("./pages/admin/TrainingDetailPage"), "TrainingDetailPage")],
  ["performances", page(() => import("./pages/admin/PerformancePage"), "PerformancePage")],
  ["disponibilite", page(() => import("./pages/admin/AvailabilityPage"), "AvailabilityPage")],
  ["rapports", page(() => import("./pages/admin/ReportsPage"), "ReportsPage")],
  ["parametres", page(() => import("./pages/admin/SettingsPage"), "SettingsPage")],
];
const AdminDashboard = page(() => import("./pages/admin/AdminDashboard"), "AdminDashboard");

const playerRoutes: [string, ReturnType<typeof page>][] = [
  ["profil", page(() => import("./pages/player/PlayerProfilePage"), "PlayerProfilePage")],
  ["statistiques", page(() => import("./pages/player/PlayerStatisticsPage"), "PlayerStatisticsPage")],
  ["performances", page(() => import("./pages/player/PlayerPerformancePage"), "PlayerPerformancePage")],
  ["matchs", page(() => import("./pages/player/PlayerMatchesPage"), "PlayerMatchesPage")],
  ["matchs/:id", page(() => import("./pages/player/PlayerMatchDetailPage"), "PlayerMatchDetailPage")],
  ["entrainements", page(() => import("./pages/player/PlayerTrainingsPage"), "PlayerTrainingsPage")],
  ["bien-etre", page(() => import("./pages/player/WellnessPage"), "WellnessPage")],
  ["recuperation", page(() => import("./pages/player/RecoveryPage"), "RecoveryPage")],
  ["objectifs", page(() => import("./pages/player/GoalsPage"), "GoalsPage")],
  ["recommandations", page(() => import("./pages/player/RecommendationsPage"), "RecommendationsPage")],
  ["notifications", page(() => import("./pages/player/NotificationsPage"), "NotificationsPage")],
  ["assistant", page(() => import("./pages/player/AssistantPage"), "AssistantPage")],
  ["parametres", page(() => import("./pages/player/PlayerSettingsPage"), "PlayerSettingsPage")],
];
const PlayerDashboard = page(() => import("./pages/player/PlayerDashboard"), "PlayerDashboard");

function dashboardFor(role: UserRole) {
  if (role === "admin") return <AdminDashboard />;
  if (role === "player") return <PlayerDashboard />;
  return <DashboardPage />;
}

const roles: UserRole[] = ["admin", "staff", "player"];

function HomeRedirect() {
  const { token, user, isLoading } = useAuth();
  if (!token) return <Navigate to="/login" replace />;
  if (isLoading) return <LoadingScreen label="Chargement de votre espace" />;
  return <Navigate to={user ? `/${user.role}` : "/login"} replace />;
}

export default function App() {
  return (
    <Suspense fallback={<LoadingScreen label="Chargement de FootPerf AI" />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<HomeRedirect />} />
        {roles.map((role) => (
          <Route
            key={role}
            path={`/${role}`}
            element={
              <ProtectedRoute role={role}>
                <AppShell />
              </ProtectedRoute>
            }
          >
            <Route index element={dashboardFor(role)} />
            {role !== "player" && <Route path="profil" element={<ProfilePage />} />}
            {role === "admin" && adminRoutes.map(([path, Component]) => <Route key={path} path={path} element={<Component />} />)}
            {role === "player" && playerRoutes.map(([path, Component]) => <Route key={path} path={path} element={<Component />} />)}
            <Route path=":module" element={<ModulePage />} />
          </Route>
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}
