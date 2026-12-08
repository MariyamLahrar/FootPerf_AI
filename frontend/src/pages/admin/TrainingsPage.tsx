import { useMemo, useState, type FormEvent } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArchiveRestore, CalendarDays, ChevronLeft, ChevronRight, List, Pencil, Plus } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge, DemoBadge, type BadgeTone } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextArea, TextInput, toNumber } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { Pagination } from "../../components/ui/Pagination";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { useTeamOptions } from "../../hooks/useAdminOptions";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import {
  formatDateTime,
  formatNumber,
  formatTime,
  fromLocalInput,
  intensityLabels,
  options,
  toLocalInput,
  trainingStatusLabels,
  trainingTypeLabels,
} from "../../lib/format";
import type { Intensity, Training, TrainingStatus, TrainingType } from "../../types";

const PAGE_SIZE = 10;
export const trainingStatusTones: Record<TrainingStatus, BadgeTone> = { planned: "blue", completed: "green", cancelled: "slate" };
const intensityTones: Record<Intensity, BadgeTone> = { low: "green", medium: "amber", high: "red" };
const WEEKDAYS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"];

function isoDate(date: Date): string {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

export function TrainingsPage() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { options: teamOptions } = useTeamOptions();
  const [view, setView] = useState<"list" | "calendar">("list");
  const [teamId, setTeamId] = useState("");
  const [status, setStatus] = useState("");
  const [type, setType] = useState("");
  const [archived, setArchived] = useState(false);
  const [page, setPage] = useState(1);
  const [month, setMonth] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const [editing, setEditing] = useState<Training | "new" | null>(null);
  const [archiving, setArchiving] = useState<Training | null>(null);

  const monthStart = month;
  const monthEnd = new Date(month.getFullYear(), month.getMonth() + 1, 0);
  const filters = { team_id: teamId, status, type, include_archived: archived };
  const listQuery = useQuery({
    queryKey: ["trainings", "list", filters, page],
    queryFn: () => adminApi.trainings({ ...filters, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
    enabled: view === "list",
  });
  const calendarQuery = useQuery({
    queryKey: ["trainings", "calendar", filters, isoDate(monthStart)],
    queryFn: () => adminApi.trainings({ ...filters, date_from: isoDate(monthStart), date_to: isoDate(monthEnd), order: "asc", page_size: 200 }),
    enabled: view === "calendar",
  });

  const days = useMemo(() => {
    const offset = (monthStart.getDay() + 6) % 7;
    const cells: (Date | null)[] = Array.from({ length: offset }, () => null);
    for (let day = 1; day <= monthEnd.getDate(); day += 1) cells.push(new Date(month.getFullYear(), month.getMonth(), day));
    while (cells.length % 7) cells.push(null);
    return cells;
  }, [month, monthStart, monthEnd]);

  const archiveMutation = useMutation({
    mutationFn: (session: Training) => adminApi.archiveTraining(session.id),
    onSuccess: (session) => {
      setArchiving(null);
      void queryClient.invalidateQueries({ queryKey: ["trainings"] });
      toast.success(session.archived_at ? "Séance archivée." : "Séance restaurée.");
    },
    onError: (error) => {
      setArchiving(null);
      toast.error(apiErrorMessage(error));
    },
  });

  const reset = <T,>(setter: (value: T) => void) => (value: T) => {
    setter(value);
    setPage(1);
  };

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="ACTIVITÉ SPORTIVE"
        title="Entraînements"
        description="Planification des séances, présences et données physiques (GPS, RPE, charge sRPE)."
        actions={<button type="button" className="btn btn-primary" onClick={() => setEditing("new")}><Plus size={16} /> Planifier une séance</button>}
      />
      <section className="panel-card table-card">
        <div className="filter-bar">
          <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes les équipes" options={teamOptions} onChange={(e) => reset(setTeamId)(e.target.value)} />
          <SelectInput aria-label="Type" value={type} placeholder="Tous les types" options={options(trainingTypeLabels)} onChange={(e) => reset(setType)(e.target.value)} />
          <SelectInput aria-label="Statut" value={status} placeholder="Tous les statuts" options={options(trainingStatusLabels)} onChange={(e) => reset(setStatus)(e.target.value)} />
          <label className="toggle-check"><input type="checkbox" checked={archived} onChange={(e) => reset(setArchived)(e.target.checked)} /> Inclure les archivées</label>
          <div className="view-toggle" role="group" aria-label="Mode d’affichage">
            <button type="button" className={view === "list" ? "active" : ""} aria-pressed={view === "list"} title="Liste" onClick={() => setView("list")}><List size={16} /></button>
            <button type="button" className={view === "calendar" ? "active" : ""} aria-pressed={view === "calendar"} title="Calendrier" onClick={() => setView("calendar")}><CalendarDays size={16} /></button>
          </div>
        </div>

        {view === "list" ? (
          <QueryState isLoading={listQuery.isLoading} error={listQuery.error} onRetry={() => void listQuery.refetch()} label="Chargement des séances">
            {listQuery.data?.items.length === 0 ? (
              <div className="table-empty"><EmptyState title="Aucune séance" description="Aucune séance ne correspond à ces critères." /></div>
            ) : (
              <div className="table-scroll">
                <table className="data-table">
                  <thead><tr><th>Date</th><th>Équipe</th><th>Séance</th><th>Intensité</th><th>Durée</th><th>Présents</th><th>Charge totale</th><th>Statut</th><th className="actions-col">Actions</th></tr></thead>
                  <tbody>
                    {listQuery.data?.items.map((session) => (
                      <tr key={session.id} className={session.archived_at ? "row-archived" : undefined}>
                        <td><Link className="link-cell" to={`/admin/entrainements/${session.id}`}><strong>{formatDateTime(session.starts_at)}</strong></Link> {session.is_demo && <DemoBadge />}</td>
                        <td>{session.team_name}</td>
                        <td>{trainingTypeLabels[session.type]}<small className="cell-sub">{session.objective ?? "Objectif non renseigné"}</small></td>
                        <td><Badge tone={intensityTones[session.intensity]}>{intensityLabels[session.intensity]}</Badge></td>
                        <td className="number-cell">{session.duration_min} min</td>
                        <td className="number-cell">{session.participants ? `${session.present}/${session.participants}` : "—"}</td>
                        <td className="number-cell">{session.total_load != null ? `${formatNumber(session.total_load)} UA` : "—"}</td>
                        <td><Badge tone={trainingStatusTones[session.status]} dot>{trainingStatusLabels[session.status]}</Badge></td>
                        <td>
                          <div className="row-actions">
                            <button type="button" className="icon-button" title="Modifier" aria-label={`Modifier la séance du ${formatDateTime(session.starts_at)}`} onClick={() => setEditing(session)}><Pencil size={16} /></button>
                            <button type="button" className="icon-button" title={session.archived_at ? "Restaurer" : "Archiver"} aria-label={`${session.archived_at ? "Restaurer" : "Archiver"} la séance`} onClick={() => setArchiving(session)}>
                              {session.archived_at ? <ArchiveRestore size={16} /> : <Archive size={16} />}
                            </button>
                            <Link className="icon-button" title="Présences et données physiques" aria-label="Ouvrir la séance" to={`/admin/entrainements/${session.id}`}><ChevronRight size={16} /></Link>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {listQuery.data && <Pagination page={page} pageSize={PAGE_SIZE} total={listQuery.data.total} onChange={setPage} />}
          </QueryState>
        ) : (
          <div className="calendar">
            <div className="calendar-header">
              <button type="button" className="icon-button" aria-label="Mois précédent" onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}><ChevronLeft size={17} /></button>
              <strong>{month.toLocaleDateString("fr-FR", { month: "long", year: "numeric" })}</strong>
              <button type="button" className="icon-button" aria-label="Mois suivant" onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))}><ChevronRight size={17} /></button>
            </div>
            <QueryState isLoading={calendarQuery.isLoading} error={calendarQuery.error} label="Chargement du calendrier">
              <div className="calendar-grid">
                {WEEKDAYS.map((day) => <div key={day} className="calendar-weekday">{day}</div>)}
                {days.map((day, index) => {
                  const sessions = day ? (calendarQuery.data?.items ?? []).filter((s) => isoDate(new Date(s.starts_at)) === isoDate(day)) : [];
                  const isToday = day && isoDate(day) === isoDate(new Date());
                  return (
                    <div key={index} className={`calendar-cell${day ? "" : " empty"}${isToday ? " today" : ""}`}>
                      {day && <span className="calendar-day">{day.getDate()}</span>}
                      {sessions.map((s) => (
                        <Link key={s.id} to={`/admin/entrainements/${s.id}`} className={`calendar-event event-${s.status}`} title={`${s.team_name} — ${trainingTypeLabels[s.type]}`}>
                          <b>{formatTime(s.starts_at)}</b> {trainingTypeLabels[s.type]}
                          <small>{s.team_name}</small>
                        </Link>
                      ))}
                    </div>
                  );
                })}
              </div>
            </QueryState>
          </div>
        )}
      </section>

      {editing && (
        <TrainingFormModal
          session={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(saved) => {
            setEditing(null);
            void queryClient.invalidateQueries({ queryKey: ["trainings"] });
            void queryClient.invalidateQueries({ queryKey: ["training", saved.id] });
            toast.success(editing === "new" ? "Séance planifiée." : "Séance mise à jour.");
          }}
        />
      )}
      <ConfirmDialog
        open={Boolean(archiving)}
        title={archiving?.archived_at ? "Restaurer cette séance ?" : "Archiver cette séance ?"}
        message={archiving?.archived_at ? "La séance réapparaîtra dans le planning et les indicateurs." : "La séance et ses données seront exclues du planning et des indicateurs. Vous pourrez la restaurer."}
        confirmLabel={archiving?.archived_at ? "Restaurer" : "Archiver"}
        tone={archiving?.archived_at ? "primary" : "danger"}
        pending={archiveMutation.isPending}
        onClose={() => setArchiving(null)}
        onConfirm={() => archiving && archiveMutation.mutate(archiving)}
      />
    </div>
  );
}

export function TrainingFormModal({ session, onClose, onSaved }: { session: Training | null; onClose: () => void; onSaved: (session: Training) => void }) {
  const { options: teamOptions } = useTeamOptions();
  const [form, setForm] = useState({
    team_id: session?.team_id ?? "",
    starts_at: toLocalInput(session?.starts_at),
    duration_min: session?.duration_min?.toString() ?? "90",
    type: session?.type ?? ("tactical" as TrainingType),
    intensity: session?.intensity ?? ("medium" as Intensity),
    objective: session?.objective ?? "",
    description: session?.description ?? "",
    location: session?.location ?? "",
    status: session?.status ?? ("planned" as TrainingStatus),
  });
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));
  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        ...form,
        starts_at: fromLocalInput(form.starts_at),
        duration_min: toNumber(form.duration_min),
        objective: form.objective || null,
        description: form.description || null,
        location: form.location || null,
      };
      return session ? adminApi.updateTraining(session.id, body) : adminApi.createTraining(body);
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
      title={session ? "Modifier la séance" : "Planifier une séance"}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="training-form" className="btn btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <span className="button-spinner" />} Enregistrer
          </button>
        </>
      }
    >
      <form id="training-form" onSubmit={submit}>
        <FormGrid>
          <Field label="Équipe" required error={errors.team_id}><SelectInput required value={form.team_id} placeholder="Choisir une équipe" options={teamOptions} onChange={(e) => set({ team_id: e.target.value })} /></Field>
          <Field label="Date et heure" required error={errors.starts_at}><TextInput type="datetime-local" required value={form.starts_at} onChange={(e) => set({ starts_at: e.target.value })} /></Field>
          <Field label="Durée (minutes)" required error={errors.duration_min}><TextInput type="number" min={15} max={240} required value={form.duration_min} onChange={(e) => set({ duration_min: e.target.value })} /></Field>
          <Field label="Lieu" error={errors.location}><TextInput maxLength={120} value={form.location} onChange={(e) => set({ location: e.target.value })} /></Field>
          <Field label="Type d’entraînement" required><SelectInput value={form.type} options={options(trainingTypeLabels)} onChange={(e) => set({ type: e.target.value as TrainingType })} /></Field>
          <Field label="Intensité" required><SelectInput value={form.intensity} options={options(intensityLabels)} onChange={(e) => set({ intensity: e.target.value as Intensity })} /></Field>
          <Field label="Statut" required hint="Annuler une séance avec présences enregistrées est impossible."><SelectInput value={form.status} options={options(trainingStatusLabels)} onChange={(e) => set({ status: e.target.value as TrainingStatus })} /></Field>
          <Field label="Objectif" error={errors.objective}><TextInput maxLength={200} value={form.objective} onChange={(e) => set({ objective: e.target.value })} /></Field>
          <Field label="Description" wide><TextArea maxLength={2000} value={form.description} onChange={(e) => set({ description: e.target.value })} /></Field>
        </FormGrid>
        <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}
