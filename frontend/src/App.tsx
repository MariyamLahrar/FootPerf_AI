import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { AppShell } from "./components/AppShell";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { LoadingScreen } from "./components/ui/LoadingScreen";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import type { UserRole } from "./types";

const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((module) => ({ default: module.DashboardPage })),
);
const ModulePage = lazy(() =>
  import("./pages/ModulePage").then((module) => ({ default: module.ModulePage })),
);
const ProfilePage = lazy(() =>
  import("./pages/ProfilePage").then((module) => ({ default: module.ProfilePage })),
);
const UsersPage = lazy(() =>
  import("./pages/UsersPage").then((module) => ({ default: module.UsersPage })),
);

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
            <Route index element={<DashboardPage />} />
            <Route path="profil" element={<ProfilePage />} />
            {role === "admin" && (
              <>
                <Route
                  path="utilisateurs"
                  element={
                    <UsersPage
                      title="Utilisateurs"
                      description="Tous les comptes ayant accès à la plateforme."
                    />
                  }
                />
                <Route
                  path="staff"
                  element={
                    <UsersPage
                      role="staff"
                      title="Staff"
                      description="Comptes des membres du staff technique."
                    />
                  }
                />
                <Route
                  path="joueurs"
                  element={
                    <UsersPage
                      role="player"
                      title="Joueurs"
                      description="Comptes des joueurs inscrits sur la plateforme."
                    />
                  }
                />
              </>
            )}
            <Route path=":module" element={<ModulePage />} />
          </Route>
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}
