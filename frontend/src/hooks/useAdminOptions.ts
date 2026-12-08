import { useQuery } from "@tanstack/react-query";
import { adminApi } from "../lib/adminApi";

/** Equipes actives pour les listes deroulantes et filtres. */
export function useTeamOptions() {
  const query = useQuery({
    queryKey: ["teams", "options"],
    queryFn: () => adminApi.teams({ status: "active" }),
    staleTime: 60_000,
  });
  return {
    teams: query.data ?? [],
    options: (query.data ?? []).map((team) => ({ value: team.id, label: `${team.name} · ${team.season}` })),
    isLoading: query.isLoading,
  };
}

/** Saisons et categories connues (equipes et matchs). */
export function useSeasonOptions() {
  const query = useQuery({ queryKey: ["teams", "filters"], queryFn: adminApi.teamFilters, staleTime: 60_000 });
  return {
    seasons: (query.data?.seasons ?? []).map((season) => ({ value: season, label: season })),
    categories: query.data?.categories ?? [],
  };
}
