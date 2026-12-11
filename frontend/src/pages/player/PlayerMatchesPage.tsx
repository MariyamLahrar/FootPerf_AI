import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CalendarDays, CalendarRange, ChevronRight, Clock, List, MapPin, Trophy } from "lucide-react";
import { Link } from "react-router-dom";
import { localDay, MonthCalendar, PlayerQuery, type CalendarMark } from "../../components/player/PlayerUI";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput, TextInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { PageHeader } from "../../components/ui/PageHeader";
import { Tabs } from "../../components/ui/Tabs";
import { formatDateTime, matchStatusLabels } from "../../lib/format";
import { playerApi, type PlayerMatch } from "../../lib/playerApi";

type Scope = "all" | "upcoming" | "played";
const resultTone = { W: "green", D: "amber", L: "red" } as const;

export function PlayerMatchesPage() {
  const [scope, setScope] = useState<Scope>("all");
  const [competition, setCompetition] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [view, setView] = useState<"list" | "calendar">("list");
  const invalidRange = Boolean(dateFrom && dateTo && dateFrom > dateTo);
  const query = useQuery({
    queryKey: ["player", "matches", scope, competition, dateFrom, dateTo],
    queryFn: () => playerApi.matches({ scope, competition, date_from: dateFrom, date_to: dateTo }),
    placeholderData: keepPreviousData,
    enabled: !invalidRange,
  });
  const data = query.data;
  const summary = data?.summary;

  const marks = useMemo(() => {
    const result: Record<string, CalendarMark[]> = {};
    for (const m of data?.items ?? []) {
      const key = localDay(m.kickoff_at);
      const tone: CalendarMark["tone"] = m.result ? resultTone[m.result] : m.status === "scheduled" ? "blue" : "slate";
      (result[key] ??= []).push({ tone, label: `${m.is_home ? "vs" : "@"} ${m.opponent}${m.goals_for !== null ? ` (${m.goals_for}-${m.goals_against})` : ""}` });
    }
    return result;
  }, [data]);

  return (
    <div className="module-page player-page">
      <PageHeader eyebrow="PERFORMANCES SPORTIVES" title="Mes matchs" description="Le calendrier de votre équipe, vos résultats et votre temps de jeu." />
      {summary && (
        <div className="kpi-grid">
          <KpiCard label="Matchs à venir" value={summary.upcoming} icon={CalendarDays} tone="blue" />
          <KpiCard label="Matchs joués" value={summary.participated} icon={Trophy} tone="green" footnote="avec participation" />
          <KpiCard label="Bilan V · N · D" value={`${summary.wins} · ${summary.draws} · ${summary.losses}`} icon={Trophy} tone="violet" footnote="matchs auxquels vous avez participé" />
          <KpiCard label="Temps de jeu" value={`${summary.minutes.toLocaleString("fr-FR")} min`} icon={Clock} tone="slate" />
        </div>
      )}
      <section className="panel-card table-card">
        <div className="filter-bar">
          <Tabs<Scope> value={scope} onChange={setScope} tabs={[{ value: "all", label: "Tous" }, { value: "upcoming", label: "À venir" }, { value: "played", label: "Joués" }]} />
          <SelectInput aria-label="Compétition" value={competition} placeholder="Toutes les compétitions" options={(data?.competitions ?? []).map((c) => ({ value: c, label: c }))} onChange={(e) => setCompetition(e.target.value)} />
          <label className="inline-field">Du <TextInput type="date" value={dateFrom} aria-label="Date de début" onChange={(e) => setDateFrom(e.target.value)} /></label>
          <label className="inline-field">au <TextInput type="date" value={dateTo} aria-label="Date de fin" onChange={(e) => setDateTo(e.target.value)} /></label>
          <div className="view-toggle">
            <button type="button" className={view === "list" ? "active" : ""} aria-label="Vue liste" aria-pressed={view === "list"} onClick={() => setView("list")}><List size={16} /></button>
            <button type="button" className={view === "calendar" ? "active" : ""} aria-label="Vue calendrier" aria-pressed={view === "calendar"} onClick={() => setView("calendar")}><CalendarRange size={16} /></button>
          </div>
        </div>
        {invalidRange && <p className="field-error">La date de début doit précéder la date de fin.</p>}
        <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
          {data && data.items.length === 0 && <div className="table-empty"><EmptyState title="Aucun match" description="Aucun match ne correspond à ces critères." /></div>}
          {data && data.items.length > 0 && view === "calendar" && (
            <div className="calendar-wrap">
              <MonthCalendar marks={marks} />
              <p className="muted-note"><i className="legend-dot dot-green" /> Victoire <i className="legend-dot dot-amber" /> Nul <i className="legend-dot dot-red" /> Défaite <i className="legend-dot dot-blue" /> À venir</p>
            </div>
          )}
          {data && data.items.length > 0 && view === "list" && (
            <ul className="match-list">
              {data.items.map((m) => <MatchRow key={m.id} match={m} />)}
            </ul>
          )}
        </PlayerQuery>
      </section>
    </div>
  );
}

function MatchRow({ match: m }: { match: PlayerMatch }) {
  const upcoming = m.status === "scheduled";
  return (
    <li>
      <Link to={`/player/matchs/${m.id}`} className={`match-row${upcoming ? " is-upcoming" : ""}`}>
        <span className="match-row-date">
          <strong>{new Date(m.kickoff_at).toLocaleDateString("fr-FR", { day: "2-digit" })}</strong>
          <small>{new Date(m.kickoff_at).toLocaleDateString("fr-FR", { month: "short" })}</small>
        </span>
        <span className="match-row-main">
          <strong>{m.team_name} {m.is_home ? "vs" : "@"} {m.opponent} {m.is_demo && <DemoBadge />}</strong>
          <small>{formatDateTime(m.kickoff_at)} · {m.competition ?? "Amical"}{m.venue ? <> · <MapPin size={11} /> {m.venue}</> : null}</small>
        </span>
        <span className="match-row-me">
          {m.my_stats ? (
            <>
              <Badge tone={m.my_stats.is_starter ? "green" : "blue"}>{m.my_stats.is_starter ? "Titulaire" : "Remplaçant"} · {m.my_stats.minutes}′</Badge>
              {(m.my_stats.goals > 0 || m.my_stats.assists > 0) && <small>{m.my_stats.goals} B · {m.my_stats.assists} PD</small>}
            </>
          ) : upcoming ? <Badge tone="blue">{matchStatusLabels[m.status]}</Badge> : m.status === "played" ? <Badge tone="slate">Non convoqué</Badge> : <Badge tone="slate">{matchStatusLabels[m.status]}</Badge>}
        </span>
        <span className="match-row-score">
          {m.goals_for !== null ? <strong>{m.goals_for} - {m.goals_against}</strong> : <small>—</small>}
          <ResultPill result={m.result} />
        </span>
        <ChevronRight size={16} className="match-row-chevron" />
      </Link>
    </li>
  );
}
