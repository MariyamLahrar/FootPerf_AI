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
import {
  fetchCurrentUser,
  getAccessToken,
  refreshAccessToken,
  setAccessToken,
  signInRequest,
  signOutRequest,
} from "../lib/api";
import type { User } from "../types";

interface AuthContextValue {
  token: string | null;
  user: User | undefined;
  isLoading: boolean;
  isAuthenticated: boolean;
  signIn: (email: string, password: string) => Promise<User>;
  signOut: () => Promise<void>;
  reloadUser: () => Promise<unknown>;
}

const AuthContext = createContext<AuthContextValue | null>(null);
const CURRENT_USER_KEY = ["auth", "current-user"];

export function AuthProvider({ children }: PropsWithChildren) {
  const [token, setToken] = useState<string | null>(() => getAccessToken());
  // Sans jeton en memoire, on tente de restaurer la session via le cookie de refresh.
  const [restoring, setRestoring] = useState(() => !getAccessToken());
  const queryClient = useQueryClient();

  const userQuery = useQuery({
    queryKey: CURRENT_USER_KEY,
    queryFn: fetchCurrentUser,
    enabled: Boolean(token),
    retry: false,
    staleTime: 60_000,
  });

  useEffect(() => {
    if (!restoring) return;
    refreshAccessToken()
      .catch(() => null)
      .finally(() => setRestoring(false));
  }, [restoring]);

  useEffect(() => {
    const onToken = (event: Event) => setToken((event as CustomEvent<string | null>).detail);
    const onUnauthorized = () => {
      setToken(null);
      queryClient.clear();
    };
    window.addEventListener("footperf:token", onToken);
    window.addEventListener("footperf:unauthorized", onUnauthorized);
    return () => {
      window.removeEventListener("footperf:token", onToken);
      window.removeEventListener("footperf:unauthorized", onUnauthorized);
    };
  }, [queryClient]);

  const signIn = useCallback(
    async (email: string, password: string) => {
      const response = await signInRequest(email, password);
      setAccessToken(response.access_token);
      try {
        return await queryClient.fetchQuery({ queryKey: CURRENT_USER_KEY, queryFn: fetchCurrentUser, staleTime: 0 });
      } catch (error) {
        setAccessToken(null);
        throw error;
      }
    },
    [queryClient],
  );

  const signOut = useCallback(async () => {
    await signOutRequest();
    setAccessToken(null);
    queryClient.clear();
  }, [queryClient]);

  const reloadUser = useCallback(() => queryClient.invalidateQueries({ queryKey: CURRENT_USER_KEY }), [queryClient]);

  const value = useMemo<AuthContextValue>(
    () => ({
      token,
      user: token ? userQuery.data : undefined,
      isLoading: restoring || (Boolean(token) && userQuery.isLoading),
      isAuthenticated: Boolean(token && userQuery.data),
      signIn,
      signOut,
      reloadUser,
    }),
    [token, restoring, userQuery.data, userQuery.isLoading, signIn, signOut, reloadUser],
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
