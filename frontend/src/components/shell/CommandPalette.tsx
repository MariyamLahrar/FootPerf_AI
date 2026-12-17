import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CornerDownLeft, Search, Shield, UserRound } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useDebounce } from "../../hooks/useDebounce";
import { adminApi } from "../../lib/adminApi";
import { staffApi } from "../../lib/staffApi";
import type { NavigationSection } from "../../lib/navigation";
import type { UserRole } from "../../types";

interface Result {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon: LucideIcon;
  to: string;
}

const normalize = (value: string) => value.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/**
 * Recherche contextuelle : modules autorises du menu + ressources accessibles au role
 * (ADMIN : joueurs et equipes ; STAFF : joueurs des equipes affectees, filtres par le serveur ;
 * PLAYER : ses propres modules uniquement).
 */
export function CommandPalette({ role, home, sections, canSearchPlayers, onClose }: { role: UserRole; home: string; sections: NavigationSection[]; canSearchPlayers: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const [term, setTerm] = useState("");
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const debounced = useDebounce(term, 250);
  const query = normalize(term.trim());

  useEffect(() => inputRef.current?.focus(), []);

  const playersQuery = useQuery({
    queryKey: ["palette", role, "players", debounced],
    queryFn: async () => {
      if (role === "admin") return (await adminApi.players({ search: debounced, page_size: 6 })).items.map((p) => ({ id: p.id, name: `${p.first_name} ${p.last_name}`, team: p.team_name }));
      return (await staffApi.players({ search: debounced, page_size: 6 })).items.map((p) => ({ id: p.id, name: `${p.first_name} ${p.last_name}`, team: p.team_name }));
    },
    enabled: canSearchPlayers && role !== "player" && debounced.trim().length >= 2,
    staleTime: 30_000,
  });
  const teamsQuery = useQuery({
    queryKey: ["palette", "admin", "teams"],
    queryFn: () => adminApi.teams(),
    enabled: role === "admin" && query.length >= 2,
    staleTime: 60_000,
  });

  const results = useMemo<Result[]>(() => {
    const modules: Result[] = sections.flatMap((section) =>
      section.items
        .filter((item) => !item.soon)
        .filter((item) => !query || normalize(item.label).includes(query) || normalize(section.title).includes(query))
        .map((item) => ({ id: `m-${item.path}`, group: "Modules", label: item.label, hint: section.title, icon: item.icon, to: item.path ? `${home}/${item.path}` : home })),
    );
    const players: Result[] = (playersQuery.data ?? []).map((p) => ({
      id: `p-${p.id}`,
      group: "Joueurs",
      label: p.name,
      hint: p.team ?? undefined,
      icon: UserRound,
      to: `${home}/joueurs/${p.id}`,
    }));
    const teams: Result[] = (teamsQuery.data ?? [])
      .filter((t) => normalize(t.name).includes(query))
      .slice(0, 5)
      .map((t) => ({ id: `t-${t.id}`, group: "Équipes", label: t.name, hint: t.season, icon: Shield, to: `${home}/equipes/${t.id}` }));
    return [...modules.slice(0, query ? 8 : 12), ...players, ...teams];
  }, [sections, query, playersQuery.data, teamsQuery.data, home]);

  useEffect(() => setActive(0), [term]);

  const open = (result: Result | undefined) => {
    if (!result) return;
    onClose();
    navigate(result.to);
  };

  let lastGroup = "";
  return (
    <div className="palette-backdrop" role="presentation" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="palette" role="dialog" aria-modal="true" aria-label="Recherche">
        <label className="palette-input">
          <Search size={17} />
          <input
            ref={inputRef}
            value={term}
            placeholder={role === "player" ? "Rechercher un module…" : "Rechercher un module, un joueur…"}
            aria-label="Rechercher"
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-results"
            aria-activedescendant={results[active] ? `palette-${results[active].id}` : undefined}
            onChange={(e) => setTerm(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              if (e.key === "ArrowDown") { e.preventDefault(); setActive((i) => Math.min(i + 1, results.length - 1)); }
              if (e.key === "ArrowUp") { e.preventDefault(); setActive((i) => Math.max(i - 1, 0)); }
              if (e.key === "Enter") { e.preventDefault(); open(results[active]); }
            }}
          />
          <kbd>Échap</kbd>
        </label>
        <div className="palette-results" id="palette-results" role="listbox">
          {results.length === 0 && (
            <div className="palette-empty">{playersQuery.isFetching ? "Recherche…" : "Aucun résultat dans les ressources autorisées."}</div>
          )}
          {results.map((result, index) => {
            const header = result.group !== lastGroup ? result.group : null;
            lastGroup = result.group;
            const Icon = result.icon;
            return (
              <div key={result.id}>
                {header && <div className="palette-group">{header}</div>}
                <button
                  type="button"
                  id={`palette-${result.id}`}
                  role="option"
                  aria-selected={index === active}
                  className={`palette-item${index === active ? " is-active" : ""}`}
                  onMouseEnter={() => setActive(index)}
                  onClick={() => open(result)}
                >
                  <Icon size={16} />
                  {result.label}
                  {result.hint && <small>{result.hint}</small>}
                </button>
              </div>
            );
          })}
        </div>
        <div className="palette-foot">
          <span><kbd>↑</kbd> <kbd>↓</kbd> naviguer</span>
          <span><kbd><CornerDownLeft size={10} /></kbd> ouvrir</span>
          <span>{role === "player" ? "Vos modules personnels" : "Résultats limités à vos droits"}</span>
        </div>
      </div>
    </div>
  );
}
