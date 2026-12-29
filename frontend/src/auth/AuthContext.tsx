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
  TOKEN_KEY,
} from "../lib/api";
import { bindConversationOwner, conversationOwner, resetConversation } from "../lib/assistantConversation";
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
// Onglets du meme navigateur : ils partagent le cookie de session ; une connexion ou une deconnexion dans l'un
// recharge les autres, ce qui efface leur memoire (conversation, caches) avant toute nouvelle identite.
// Un seul canal par onglet : un BroadcastChannel ne recoit pas ses propres messages.
const authChannel: BroadcastChannel | null = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel("footperf-auth");

/** Sujet du jeton, lu sans verification : sert uniquement a EFFACER plus tot, jamais a accorder un acces. */
function tokenSubject(token: string): string | null {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.sub === "string" ? payload.sub : null;
  } catch {
    return null;
  }
}

function broadcast(type: "signin" | "signout") {
  authChannel?.postMessage({ type });
}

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

  // Isolation des conversations et des caches : liee a l'identite verifiee par le serveur (/auth/me).
  const verifiedId = token && userQuery.data ? String(userQuery.data.id) : null;
  useEffect(() => {
    bindConversationOwner(verifiedId);
  }, [verifiedId]);

  useEffect(() => {
    if (!authChannel) return;
    authChannel.onmessage = () => {
      resetConversation();
      queryClient.clear();
      // connexion ou deconnexion dans un autre onglet : le jeton de cet onglet n'est plus celui de la session
      // courante ; au rechargement, la session est restauree par le cookie partage (ou l'onglet revient a la connexion)
      sessionStorage.removeItem(TOKEN_KEY);
      window.location.reload();
    };
    return () => {
      authChannel.onmessage = null;
    };
  }, [queryClient]);

  useEffect(() => {
    const onToken = (event: Event) => {
      const next = (event as CustomEvent<string | null>).detail;
      if (!next || tokenSubject(next) !== conversationOwner()) resetConversation();
      setToken(next);
      // nouveau jeton (connexion ou rafraichissement) : l'identite est reverifiee par le serveur
      if (next) void queryClient.invalidateQueries({ queryKey: CURRENT_USER_KEY });
    };
    const onUnauthorized = () => {
      resetConversation();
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
      // aucune donnee du compte precedent ne survit a une nouvelle connexion
      resetConversation();
      queryClient.clear();
      setAccessToken(response.access_token);
      try {
        const user = await queryClient.fetchQuery({ queryKey: CURRENT_USER_KEY, queryFn: fetchCurrentUser, staleTime: 0 });
        broadcast("signin");
        return user;
      } catch (error) {
        setAccessToken(null);
        throw error;
      }
    },
    [queryClient],
  );

  const signOut = useCallback(async () => {
    resetConversation(); // annule aussi une generation en cours : sa reponse ne sera jamais affichee
    try {
      await signOutRequest();
    } finally {
      setAccessToken(null);
      queryClient.clear();
      broadcast("signout");
    }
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
