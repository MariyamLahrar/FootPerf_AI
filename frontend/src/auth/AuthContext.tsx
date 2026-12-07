import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchCurrentUser, signInRequest, TOKEN_KEY } from "../lib/api";
import type { User } from "../types";

interface AuthContextValue {
  token: string | null;
  user: User | undefined;
  isLoading: boolean;
  isAuthenticated: boolean;
  signIn: (email: string, password: string) => Promise<User>;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: PropsWithChildren) {
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem(TOKEN_KEY));
  const queryClient = useQueryClient();
  const userQuery = useQuery({
    queryKey: ["auth", "current-user"],
    queryFn: fetchCurrentUser,
    enabled: Boolean(token),
    retry: false,
  });

  useEffect(() => {
    const handleUnauthorized = () => {
      sessionStorage.removeItem(TOKEN_KEY);
      setToken(null);
      queryClient.clear();
    };
    window.addEventListener("footperf:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("footperf:unauthorized", handleUnauthorized);
  }, [queryClient]);

  const signIn = useCallback(
    async (email: string, password: string) => {
      const response = await signInRequest(email, password);
      sessionStorage.setItem(TOKEN_KEY, response.access_token);
      setToken(response.access_token);
      try {
        return await queryClient.fetchQuery({
          queryKey: ["auth", "current-user"],
          queryFn: fetchCurrentUser,
          staleTime: 30_000,
        });
      } catch (error) {
        sessionStorage.removeItem(TOKEN_KEY);
        setToken(null);
        throw error;
      }
    },
    [queryClient],
  );

  const signOut = useCallback(() => {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken(null);
    queryClient.clear();
  }, [queryClient]);

  const value = useMemo<AuthContextValue>(
    () => ({
      token,
      user: userQuery.data,
      isLoading: Boolean(token) && userQuery.isLoading,
      isAuthenticated: Boolean(token && userQuery.data),
      signIn,
      signOut,
    }),
    [token, userQuery.data, userQuery.isLoading, signIn, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth doit etre utilise dans AuthProvider");
  }
  return context;
}
