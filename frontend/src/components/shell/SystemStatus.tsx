import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";

interface Health {
  status: string;
  environment?: string;
  database?: string;
}

/**
 * Indicateur de disponibilite reellement verifie : GET /health (API + base PostgreSQL),
 * actualise toutes les 60 s. Aucun etat « operationnel » n'est affiche sans reponse du serveur.
 */
export function useSystemHealth() {
  return useQuery({
    queryKey: ["system", "health"],
    queryFn: async () => (await api.get<Health>("/health", { timeout: 6000 })).data,
    refetchInterval: 60_000,
    refetchOnWindowFocus: true,
    retry: 0,
    staleTime: 30_000,
  });
}

export function systemState(query: ReturnType<typeof useSystemHealth>) {
  if (query.isLoading) return { tone: "checking", label: "Vérification…", detail: "Vérification de l’API et de la base en cours." };
  if (query.isError || !query.data) return { tone: "down", label: "API injoignable", detail: "Le serveur ne répond pas à la vérification /health." };
  if (query.data.status !== "ok" || (query.data.database && query.data.database !== "up"))
    return { tone: "degraded", label: "Base indisponible", detail: "L’API répond mais la base PostgreSQL n’est pas joignable." };
  return { tone: "ok", label: "Système opérationnel", detail: "API et base PostgreSQL vérifiées (actualisation toutes les 60 s)." };
}

export function SystemStatus() {
  const query = useSystemHealth();
  const state = systemState(query);
  const checked = query.dataUpdatedAt ? new Date(query.dataUpdatedAt).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) : null;
  return (
    <button
      type="button"
      className={`system-status is-${state.tone}`}
      title={`${state.detail}${checked ? ` Dernière vérification : ${checked}.` : ""} Cliquer pour revérifier.`}
      aria-label={`${state.label}. ${state.detail}`}
      onClick={() => void query.refetch()}
    >
      <i aria-hidden="true" />
      <span>{state.label}</span>
    </button>
  );
}
