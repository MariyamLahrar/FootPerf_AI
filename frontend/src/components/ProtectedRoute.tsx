import { useEffect, type PropsWithChildren } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import type { UserRole } from "../types";
import { LoadingScreen } from "./ui/LoadingScreen";

interface ProtectedRouteProps extends PropsWithChildren {
  role?: UserRole;
}

export function ProtectedRoute({ children, role }: ProtectedRouteProps) {
  const { token, user, isLoading, signOut } = useAuth();
  const location = useLocation();

  useEffect(() => {
    if (token && !isLoading && !user) signOut();
  }, [token, isLoading, user, signOut]);

  if (!token) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  if (isLoading) return <LoadingScreen label="Vérification de la session" />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (role && user.role !== role) return <Navigate to={`/${user.role}`} replace />;
  return children;
}
