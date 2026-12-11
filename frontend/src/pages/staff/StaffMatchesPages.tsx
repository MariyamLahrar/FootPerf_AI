import { useEffect, useMemo, useState, type FormEvent } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, MapPin, Pencil, Plus, RotateCcw, Save, Search, Shirt, Trophy, UserMinus, UserPlus } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { dash, ExportButtons, FORMATION_SLOTS, Pitch, positionText, StaffAvailabilityBadge, StaffGate, TeamSelect, type PitchPlayer } from "../../components/staff/StaffUI";
import { Badge, DemoBadge, ResultPill } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextArea, TextInput, toNumber } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { Pagination } from "../../components/ui/Pagination";
import { QueryState } from "../../components/ui/QueryState";
import { Tabs } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { useDebounce } from "../../hooks/useDebounce";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { currentSeason, formatDateTime, fromLocalInput, matchStatusLabels, options, toLocalInput } from "../../lib/format";
import { FORMATIONS, reportPath, staffApi, useStaffContext, type LineupRow, type StaffMatch, type StaffMatchDetail, type StaffPlayer } from "../../lib/staffApi";
import type { MatchStatus } from "../../types";

const PAGE_SIZE = 10;
const statusTones: Record<MatchStatus, "blue" | "green" | "amber" | "slate"> = { scheduled: "blue", played: "green", postponed: "amber", cancelled: "slate" };

export function StaffMatchesPage() {
  return (
    <StaffGate module="matches">
      <MatchesContent />
    </StaffGate>
  );
}

function MatchesContent() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const context = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const [status, setStatus] = useState("");
  const [season, setSeason] = useState("");
  const [competition, setCompetition] = useState("");
  const [search, setSearch] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const debounced = useDebounce(search);
  const query = useQuery({
    queryKey: ["staff", "matches", teamId, status, season, competition, debounced, dateFrom, dateTo, page],
    queryFn: () => staffApi.matches({ team_id: teamId, status, season, competition, search: debounced, date_from: dateFrom, date_to: dateTo, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });
  const reset = (setter: (v: string) => void) => (value: string) => {
    setter(value);
    setPage(1);
  };
  return (
    <div className="module-page">
      <PageHeader
        eyebrow="GESTION SPORTIVE"
        title="Matchs"
        description="Calendrier, résultats, compositions et statistiques. Les modifications sont visibles dans les espaces ADMIN et PLAYER."
        actions={query.data?.can_create && <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}><Plus size={16} /> Nouveau match</button>}
      />
      <section className="panel-card table-card">
        <div className="filter-bar">
          <label className="search-input"><Search size={16} /><input type="search" placeholder="Adversaire" value={search} aria-label="Rechercher un adversaire" onChange={(e) => reset(setSearch)(e.target.value)} /></label>
          <TeamSelect value={teamId} onChange={reset(setTeamId)} />
          <SelectInput aria-label="Statut" value={status} placeholder="Tous les statuts" options={options(matchStatusLabels)} onChange={(e) => reset(setStatus)(e.target.value)} />
          <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={(context.data?.seasons ?? []).map((s) => ({ value: s, label: s }))} onChange={(e) => reset(setSeason)(e.target.value)} />
          <SelectInput aria-label="Compétition" value={competition} placeholder="Toutes les compétitions" options={(query.data?.competitions ?? []).map((c) => ({ value: c, label: c }))} onChange={(e) => reset(setCompetition)(e.target.value)} />
          <input className="input" type="date" aria-label="Du" value={dateFrom} onChange={(e) => reset(setDateFrom)(e.target.value)} />
          <input className="input" type="date" aria-label="Au" value={dateTo} onChange={(e) => reset(setDateTo)(e.target.value)} />
        </div>
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement des matchs">
          {query.data?.items.length === 0 ? (
            <div className="table-empty"><EmptyState title="Aucun match" description="Aucun match ne correspond à ces critères." /></div>
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead><tr><th>Date</th><th>Match</th><th>Équipe</th><th>Compétition</th><th>Statut</th><th>Score</th><th>Schéma</th><th>Joueurs</th></tr></thead>
                <tbody>
                  {query.data?.items.map((m) => (
                    <tr key={m.id}>
                      <td>{formatDateTime(m.kickoff_at)}</td>
                      <td><Link className="link-cell" to={`/staff/matchs/${m.id}`}><strong>{m.is_home ? "vs" : "@"} {m.opponent}</strong></Link> {m.is_demo && <DemoBadge />}</td>
                      <td>{m.team_name}</td>
                      <td>{m.competition ?? "—"}</td>
                      <td><Badge tone={statusTones[m.status]}>{matchStatusLabels[m.status]}</Badge></td>
                      <td>{m.status === "played" ? <><ResultPill result={m.result} /> {m.goals_for}-{m.goals_against}</> : "—"}</td>
                      <td>{m.formation ?? "—"}</td>
                      <td>{m.participants || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {query.data && <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />}
        </QueryState>
      </section>
      {creating && (
        <StaffMatchForm
          match={null}
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            void queryClient.invalidateQueries({ queryKey: ["staff"] });
            toast.success("Match créé.");
          }}
        />
      )}
    </div>
  );
}

function StaffMatchForm({ match, onClose, onSaved }: { match: StaffMatch | null; onClose: () => void; onSaved: () => void }) {
  const context = useStaffContext();
  const teams = context.data?.teams ?? [];
  const [form, setForm] = useState({
    team_id: match?.team_id ?? teams[0]?.id ?? "",
    opponent: match?.opponent ?? "",
    kickoff_at: toLocalInput(match?.kickoff_at),
    venue: match?.venue ?? "",
    competition: match?.competition ?? "",
    season: match?.season ?? teams[0]?.season ?? currentSeason(),
    is_home: match?.is_home ?? true,
    status: match?.status ?? ("scheduled" as MatchStatus),
    goals_for: match?.goals_for?.toString() ?? "",
    goals_against: match?.goals_against?.toString() ?? "",
    notes: match?.notes ?? "",
    formation: match?.formation ?? "",
  });
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));
  const played = form.status === "played";
  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        ...form,
        kickoff_at: fromLocalInput(form.kickoff_at),
        venue: form.venue || null,
        competition: form.competition || null,
        notes: form.notes || null,
        formation: form.formation || null,
        goals_for: played ? toNumber(form.goals_for) : null,
        goals_against: played ? toNumber(form.goals_against) : null,
      };
      return match ? staffApi.updateMatch(match.id, body) : staffApi.createMatch(body);
    },
    onSuccess: onSaved,
  });
  const errors = apiFieldErrors(mutation.error);
  function submit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate();
  }
  return (
    <Modal
      open
      size="lg"
      title={match ? "Modifier le match" : "Nouveau match"}
      description="Le match est créé pour une de vos équipes affectées."
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="staff-match-form" className="btn btn-primary" disabled={mutation.isPending}>{mutation.isPending && <span className="button-spinner" />} Enregistrer</button>
        </>
      }
    >
      <form id="staff-match-form" onSubmit={submit}>
        <FormError message={mutation.error && !Object.keys(errors).length ? apiErrorMessage(mutation.error) : null} />
        <FormGrid>
          <Field label="Équipe" required error={errors.team_id}>
            <SelectInput required value={form.team_id} options={context.teamOptions} onChange={(e) => {
              const team = teams.find((t) => t.id === e.target.value);
              set({ team_id: e.target.value, season: team?.season ?? form.season });
            }} />
          </Field>
          <Field label="Adversaire" required error={errors.opponent}><TextInput required minLength={2} maxLength={100} value={form.opponent} onChange={(e) => set({ opponent: e.target.value })} /></Field>
          <Field label="Date et heure" required error={errors.kickoff_at}><TextInput type="datetime-local" required value={form.kickoff_at} onChange={(e) => set({ kickoff_at: e.target.value })} /></Field>
          <Field label="Lieu" required><SelectInput value={form.is_home ? "home" : "away"} options={[{ value: "home", label: "Domicile" }, { value: "away", label: "Extérieur" }]} onChange={(e) => set({ is_home: e.target.value === "home" })} /></Field>
          <Field label="Stade" error={errors.venue}><TextInput maxLength={120} value={form.venue} onChange={(e) => set({ venue: e.target.value })} /></Field>
          <Field label="Compétition" error={errors.competition}><TextInput maxLength={100} value={form.competition} onChange={(e) => set({ competition: e.target.value })} /></Field>
          <Field label="Saison" required error={errors.season} hint="Format AAAA-AAAA"><TextInput required pattern="\d{4}-\d{4}" value={form.season} onChange={(e) => set({ season: e.target.value })} /></Field>
          <Field label="Statut" required><SelectInput value={form.status} options={options(matchStatusLabels)} onChange={(e) => set({ status: e.target.value as MatchStatus })} /></Field>
          {played && (
            <>
              <Field label="Buts marqués" required error={errors.goals_for}><TextInput type="number" min={0} max={30} required value={form.goals_for} onChange={(e) => set({ goals_for: e.target.value })} /></Field>
              <Field label="Buts encaissés" required error={errors.goals_against}><TextInput type="number" min={0} max={30} required value={form.goals_against} onChange={(e) => set({ goals_against: e.target.value })} /></Field>
            </>
          )}
          <Field label="Schéma tactique" error={errors.formation}><SelectInput value={form.formation} placeholder="Non défini" options={FORMATIONS.map((f) => ({ value: f, label: f }))} onChange={(e) => set({ formation: e.target.value })} /></Field>
          <Field label="Notes" wide error={errors.notes}><TextArea maxLength={2000} value={form.notes} onChange={(e) => set({ notes: e.target.value })} /></Field>
        </FormGrid>
      </form>
    </Modal>
  );
}

// ------------------------------------------------------------------ fiche de match
type MatchTab = "lineup" | "stats";

export function StaffMatchDetailPage() {
  return (
    <StaffGate module="matches">
      <MatchDetailContent />
    </StaffGate>
  );
}

function MatchDetailContent() {
  const { id = "" } = useParams();
  const toast = useToast();
  const queryClient = useQueryClient();
  const { can } = useStaffContext();
  const [tab, setTab] = useState<MatchTab>("lineup");
  const [editing, setEditing] = useState(false);
  const query = useQuery({ queryKey: ["staff", "match", id], queryFn: () => staffApi.match(id) });
  const match = query.data;
  const onDetail = (detail: StaffMatchDetail) => {
    queryClient.setQueryData(["staff", "match", id], detail);
    void queryClient.invalidateQueries({ queryKey: ["staff", "matches"] });
    void queryClient.invalidateQueries({ queryKey: ["staff", "overview"] });
  };
  return (
    <div className="module-page">
      <Link to="/staff/matchs" className="back-link"><ArrowLeft size={15} /> Matchs</Link>
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {match && (
          <>
            <section className="panel-card detail-hero">
              <span className="report-icon"><Trophy size={22} /></span>
              <div className="detail-hero-copy">
                <div className="detail-hero-title">
                  <h1>{match.team_name} {match.is_home ? "vs" : "@"} {match.opponent}</h1>
                  <Badge tone={statusTones[match.status]}>{matchStatusLabels[match.status]}</Badge>
                  {match.is_demo && <DemoBadge />}
                </div>
                <div className="hero-facts">
                  <span><CalendarDays size={14} /> {formatDateTime(match.kickoff_at)}</span>
                  <span><MapPin size={14} /> {match.venue ?? (match.is_home ? "Domicile" : "Extérieur")}</span>
                  <span><Trophy size={14} /> {match.competition ?? "—"} · {match.season}</span>
                  <span><Shirt size={14} /> Schéma {match.formation ?? "non défini"}</span>
                </div>
                {match.notes && <p className="detail-hero-description">{match.notes}</p>}
              </div>
              {match.status === "played" && <div className="staff-score"><ResultPill result={match.result} /> <strong>{match.goals_for} - {match.goals_against}</strong></div>}
              <div className="row-actions">
                {match.permissions.edit_match && <button type="button" className="btn btn-ghost" onClick={() => setEditing(true)}><Pencil size={15} /> Modifier / score</button>}
                {can("view_reports") && <ExportButtons path={reportPath.match(match.id)} />}
              </div>
            </section>
            {match.status === "played" && (
              <div className="stat-strip" style={{ marginTop: 14 }}>
                <div><small>Tirs (cadrés)</small><strong>{dash(match.totals.shots)} ({dash(match.totals.shots_on_target)})</strong></div>
                <div><small>Précision passes</small><strong>{dash(match.totals.pass_accuracy, " %")}</strong></div>
                <div><small>Duels gagnés</small><strong>{dash(match.totals.duel_success, " %")}</strong></div>
                <div><small>Tacles / interceptions</small><strong>{dash(match.totals.tackles)} / {dash(match.totals.interceptions)}</strong></div>
                <div><small>xG cumulés</small><strong>{dash(match.totals.xg, "", 2)}</strong></div>
                <div><small>Cartons J / R</small><strong>{dash(match.totals.yellow_cards)} / {dash(match.totals.red_cards)}</strong></div>
              </div>
            )}
            <div style={{ margin: "16px 0 12px" }}>
              <Tabs<MatchTab> value={tab} onChange={setTab} tabs={[{ value: "lineup", label: "Composition" }, { value: "stats", label: "Statistiques individuelles", count: match.stats.length }]} />
            </div>
            {tab === "lineup" && <LineupEditor match={match} onSaved={(d) => { onDetail(d); toast.success("Composition enregistrée."); }} />}
            {tab === "stats" && <StatsEditor match={match} onSaved={(d) => { onDetail(d); toast.success("Statistiques enregistrées."); }} />}
            {editing && (
              <StaffMatchForm
                match={match}
                onClose={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  void queryClient.invalidateQueries({ queryKey: ["staff"] });
                  toast.success("Match mis à jour.");
                }}
              />
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}

function initialLineup(match: StaffMatchDetail) {
  const slots: (string | null)[] = Array(11).fill(null);
  const subs: string[] = [];
  const unslotted: string[] = [];
  for (const row of match.stats) {
    if (row.is_starter && row.lineup_slot !== null && row.lineup_slot < 11 && !slots[row.lineup_slot]) slots[row.lineup_slot] = row.player_id;
    else if (row.is_starter) unslotted.push(row.player_id);
    else subs.push(row.player_id);
  }
  for (const pid of unslotted) {
    const free = slots.indexOf(null);
    if (free >= 0) slots[free] = pid;
  }
  return { formation: match.formation ?? "4-3-3", slots, subs };
}

function LineupEditor({ match, onSaved }: { match: StaffMatchDetail; onSaved: (detail: StaffMatchDetail) => void }) {
  const toast = useToast();
  const editable = match.permissions.edit_lineup && match.status !== "cancelled";
  const [state, setState] = useState(() => initialLineup(match));
  const [selected, setSelected] = useState<number | null>(null);
  const [dirty, setDirty] = useState(false);
  useEffect(() => {
    setState(initialLineup(match));
    setDirty(false);
  }, [match]);
  const roster = useMemo(() => new Map(match.roster.map((p) => [p.id, p])), [match.roster]);
  const statsById = useMemo(() => new Map(match.stats.map((s) => [s.player_id, s])), [match.stats]);
  const layout = FORMATION_SLOTS[state.formation] ?? FORMATION_SLOTS["4-3-3"];

  const pitchPlayer = (pid: string | null): PitchPlayer | null => {
    if (!pid) return null;
    const p = roster.get(pid);
    const s = statsById.get(pid);
    const name = p ? `${p.first_name} ${p.last_name}` : s?.player_name ?? "Joueur";
    return { id: pid, name, number: p?.jersey_number ?? s?.jersey_number ?? null, warning: p && p.availability.status !== "available" ? p.availability.label : null };
  };

  const update = (fn: (s: typeof state) => typeof state) => {
    setState((current) => fn({ ...current, slots: [...current.slots], subs: [...current.subs] }));
    setDirty(true);
  };
  const removeEverywhere = (s: typeof state, pid: string) => {
    s.slots = s.slots.map((x) => (x === pid ? null : x));
    s.subs = s.subs.filter((x) => x !== pid);
    return s;
  };
  const place = (slot: number, pid: string) =>
    update((s) => {
      removeEverywhere(s, pid);
      s.slots[slot] = pid;
      return s;
    });
  const asStarter = (pid: string) => {
    const target = selected ?? state.slots.indexOf(null);
    if (target < 0) {
      toast.error("Les 11 postes sont occupés : sélectionnez un poste sur le terrain pour remplacer.");
      return;
    }
    place(target, pid);
    setSelected(null);
  };
  const asSub = (pid: string) => update((s) => ({ ...removeEverywhere(s, pid), subs: [...s.subs.filter((x) => x !== pid), pid] }));
  const remove = (pid: string) => update((s) => removeEverywhere(s, pid));

  const save = useMutation({
    mutationFn: () => {
      const rows: LineupRow[] = [
        ...state.slots.flatMap((pid, index) => (pid ? [{ player_id: pid, is_starter: true, position: layout[index].position, lineup_slot: index }] : [])),
        ...state.subs.map((pid) => ({ player_id: pid, is_starter: false, position: roster.get(pid)?.primary_position ?? statsById.get(pid)?.primary_position ?? null, lineup_slot: null })),
      ];
      return staffApi.saveLineup(match.id, state.formation, rows);
    },
    onSuccess: onSaved,
    onError: (error) => toast.error(apiErrorMessage(error)),
  });

  const starters = state.slots.filter(Boolean).length;
  const inLineup = new Set([...state.slots.filter(Boolean), ...state.subs] as string[]);
  const groups = ["Gardiens", "Défenseurs", "Milieux", "Attaquants"];

  return (
    <section className="panel-card staff-section">
      <div className="panel-heading">
        <div>
          <h3>Composition sur le terrain</h3>
          <p>{editable ? "Cliquez un poste puis « Titulaire » sur un joueur, ou glissez-déposez un joueur sur un poste. Double-clic sur un poste pour le libérer." : "Lecture seule pour votre profil."}</p>
        </div>
        {editable && (
          <div className="row-actions">
            <SelectInput aria-label="Schéma" value={state.formation} options={FORMATIONS.map((f) => ({ value: f, label: f }))} onChange={(e) => update((s) => ({ ...s, formation: e.target.value }))} />
            <button type="button" className="btn btn-ghost" disabled={!dirty} onClick={() => { setState(initialLineup(match)); setDirty(false); }}><RotateCcw size={15} /> Annuler</button>
            <button type="button" className="btn btn-primary" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>{save.isPending ? <span className="button-spinner" /> : <Save size={15} />} Enregistrer</button>
          </div>
        )}
      </div>
      <div className="lineup-legend">
        <span>{starters}/11 titulaires · {state.subs.length} remplaçant(s)</span>
        <span>Poste orange : joueur indisponible ou en reprise</span>
      </div>
      <div className="lineup-layout" style={{ marginTop: 12 }}>
        <Pitch
          formation={state.formation}
          slots={state.slots.map(pitchPlayer)}
          selected={selected}
          editable={editable}
          onSelect={(slot) => setSelected(selected === slot ? null : slot)}
          onDropPlayer={place}
          onClear={(slot) => update((s) => { s.slots[slot] = null; return s; })}
        />
        <div>
          {state.subs.length > 0 && (
            <>
              <h4 className="sub-heading">Remplaçants</h4>
              <div className="lineup-roster" style={{ marginBottom: 12 }}>
                {state.subs.map((pid) => {
                  const p = pitchPlayer(pid)!;
                  const s = statsById.get(pid);
                  return (
                    <div key={pid} className="lineup-player is-sub">
                      <span className="lineup-number">{p.number ?? "?"}</span>
                      <div><strong>{p.name}</strong><small>{s ? `${s.minutes} min jouée(s)` : "Remplaçant"}</small></div>
                      {editable && <button type="button" className="icon-button" title="Retirer" onClick={() => remove(pid)}><UserMinus size={15} /></button>}
                    </div>
                  );
                })}
              </div>
            </>
          )}
          <h4 className="sub-heading">Effectif ({match.roster.length})</h4>
          <div className="lineup-roster">
            {groups.map((group) => {
              const players = match.roster.filter((p) => p.position_group === group);
              if (!players.length) return null;
              return (
                <div key={group}>
                  <div className="cal-list-day">{group}</div>
                  {players.map((p: StaffPlayer) => {
                    const isStarter = state.slots.includes(p.id);
                    const isSub = state.subs.includes(p.id);
                    return (
                      <div
                        key={p.id}
                        className={`lineup-player${isStarter ? " is-starter" : isSub ? " is-sub" : ""}${p.availability.status !== "available" ? " is-unavailable" : ""}`}
                        draggable={editable}
                        onDragStart={(event) => event.dataTransfer.setData("text/player-id", p.id)}
                        style={{ marginBottom: 6 }}
                      >
                        <span className="lineup-number">{p.jersey_number ?? "?"}</span>
                        <div>
                          <strong>{p.first_name} {p.last_name}</strong>
                          <small>{positionText(p.primary_position)}{isStarter ? " · titulaire" : isSub ? " · remplaçant" : ""}</small>
                        </div>
                        {p.availability.status !== "available" && <StaffAvailabilityBadge availability={p.availability} />}
                        {editable && (
                          <>
                            {!isStarter && <button type="button" className="icon-button" title="Titulaire" aria-label={`Titulaire : ${p.first_name} ${p.last_name}`} onClick={() => asStarter(p.id)}><UserPlus size={15} /></button>}
                            {!isSub && <button type="button" className="btn btn-ghost btn-sm" onClick={() => asSub(p.id)}>Remp.</button>}
                            {inLineup.has(p.id) && <button type="button" className="icon-button" title="Retirer" onClick={() => remove(p.id)}><UserMinus size={15} /></button>}
                          </>
                        )}
                      </div>
                    );
                  })}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}

const STAT_COLUMNS: { key: string; label: string; title: string; step?: number }[] = [
  { key: "minutes", label: "Min", title: "Minutes jouées" },
  { key: "goals", label: "B", title: "Buts" },
  { key: "assists", label: "PD", title: "Passes décisives" },
  { key: "shots", label: "Tirs", title: "Tirs" },
  { key: "shots_on_target", label: "Cadr.", title: "Tirs cadrés" },
  { key: "passes_attempted", label: "P.tent", title: "Passes tentées" },
  { key: "passes_completed", label: "P.réus", title: "Passes réussies" },
  { key: "dribbles_attempted", label: "Drb", title: "Dribbles tentés" },
  { key: "dribbles_completed", label: "Drb✓", title: "Dribbles réussis" },
  { key: "duels", label: "Duels", title: "Duels disputés" },
  { key: "duels_won", label: "D.gag", title: "Duels gagnés" },
  { key: "tackles", label: "Tac", title: "Tacles" },
  { key: "interceptions", label: "Int", title: "Interceptions" },
  { key: "fouls", label: "F", title: "Fautes" },
  { key: "yellow_cards", label: "CJ", title: "Cartons jaunes" },
  { key: "red_cards", label: "CR", title: "Cartons rouges" },
  { key: "xg", label: "xG", title: "Expected goals (si disponible)", step: 0.01 },
  { key: "xa", label: "xA", title: "Expected assists (si disponible)", step: 0.01 },
];

type StatRow = Record<string, string | boolean | null> & { player_id: string; player_name: string; jersey_number: string; is_starter: boolean; position: string | null };

function StatsEditor({ match, onSaved }: { match: StaffMatchDetail; onSaved: (detail: StaffMatchDetail) => void }) {
  const toast = useToast();
  const editable = match.permissions.edit_stats && match.status === "played";
  const build = () =>
    match.stats.map((s) => {
      const row: StatRow = { player_id: s.player_id, player_name: s.player_name, jersey_number: String(s.jersey_number ?? ""), is_starter: s.is_starter, position: s.position };
      for (const c of STAT_COLUMNS) {
        const value = s[c.key as keyof typeof s] as number | null;
        row[c.key] = value === null || value === undefined ? "" : String(value);
      }
      return row;
    });
  const [rows, setRows] = useState<StatRow[]>(build);
  const [dirty, setDirty] = useState(false);
  useEffect(() => {
    setRows(build());
    setDirty(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [match]);
  const save = useMutation({
    mutationFn: () =>
      staffApi.saveStats(
        match.id,
        rows.map((r) => {
          const out: Record<string, unknown> = { player_id: r.player_id, is_starter: r.is_starter, position: r.position };
          for (const c of STAT_COLUMNS) {
            const n = toNumber(String(r[c.key] ?? ""));
            out[c.key] = c.key === "xg" || c.key === "xa" ? n : n ?? 0;
          }
          return out;
        }),
      ),
    onSuccess: onSaved,
    onError: (error) => toast.error(apiErrorMessage(error)),
  });
  if (!match.stats.length) {
    return <section className="panel-card"><EmptyState title="Aucune composition" description="Enregistrez d’abord la composition : les statistiques se saisissent pour les joueurs retenus." /></section>;
  }
  return (
    <section className="panel-card table-card">
      <div className="panel-heading" style={{ padding: "14px 16px 0" }}>
        <div>
          <h3>Statistiques individuelles et temps de jeu</h3>
          <p>{editable ? "Saisie contrôlée : tirs cadrés ≤ tirs, passes réussies ≤ tentées, buts ≤ score de l’équipe." : match.status !== "played" ? "Saisie possible lorsque le match est joué (score enregistré)." : "Lecture seule pour votre profil."}</p>
        </div>
        {editable && (
          <div className="row-actions">
            <button type="button" className="btn btn-ghost" disabled={!dirty} onClick={() => { setRows(build()); setDirty(false); }}><RotateCcw size={15} /> Annuler</button>
            <button type="button" className="btn btn-primary" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>{save.isPending ? <span className="button-spinner" /> : <Save size={15} />} Enregistrer</button>
          </div>
        )}
      </div>
      <div className="table-scroll">
        <table className="data-table compact-table">
          <thead>
            <tr>
              <th className="sticky-name">Joueur</th><th>Rôle</th>
              {STAT_COLUMNS.map((c) => <th key={c.key} title={c.title}>{c.label}</th>)}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={row.player_id}>
                <td className="sticky-name"><Link className="link-cell" to={`/staff/joueurs/${row.player_id}`}><strong>{row.jersey_number ? `${row.jersey_number}. ` : ""}{row.player_name}</strong></Link></td>
                <td>{row.is_starter ? <Badge tone="green">Tit.</Badge> : <Badge tone="blue">Remp.</Badge>} {positionText(row.position as never)}</td>
                {STAT_COLUMNS.map((c) => (
                  <td key={c.key}>
                    <input
                      className="grid-input"
                      type="number"
                      min={0}
                      step={c.step ?? 1}
                      aria-label={`${c.title} — ${row.player_name}`}
                      disabled={!editable}
                      value={String(row[c.key] ?? "")}
                      onChange={(e) => {
                        const value = e.target.value;
                        setRows((current) => current.map((r, i) => (i === index ? { ...r, [c.key]: value } : r)));
                        setDirty(true);
                      }}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
