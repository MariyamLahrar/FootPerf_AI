import { useEffect, useState, type FormEvent } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Ban, CalendarDays, Clock, Download, FileUp, ListChecks, MapPin, Pencil, Plus, RotateCcw, Save, Target, Trash2 } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { dash, ExportButtons, StaffGate, TeamSelect } from "../../components/staff/StaffUI";
import { Badge, DemoBadge } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextArea, TextInput, toNumber } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { Pagination } from "../../components/ui/Pagination";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { apiErrorMessage, apiFieldErrors, downloadFile } from "../../lib/api";
import {
  attendanceLabels,
  formatDateTime,
  fromLocalInput,
  intensityLabels,
  options,
  toLocalInput,
  trainingStatusLabels,
  trainingTypeLabels,
} from "../../lib/format";
import {
  reportPath,
  staffApi,
  useStaffContext,
  type AttendanceRow,
  type Exercise,
  type GpsImportResult,
  type StaffTraining,
  type StaffTrainingDetail,
} from "../../lib/staffApi";
import type { AttendanceStatus, Intensity, TrainingStatus, TrainingType } from "../../types";

const PAGE_SIZE = 10;
const statusTones: Record<TrainingStatus, "blue" | "green" | "slate"> = { planned: "blue", completed: "green", cancelled: "slate" };

export function StaffTrainingsPage() {
  return (
    <StaffGate module="trainings">
      <TrainingsContent />
    </StaffGate>
  );
}

function TrainingsContent() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [teamId, setTeamId] = useState("");
  const [status, setStatus] = useState("");
  const [type, setType] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const query = useQuery({
    queryKey: ["staff", "trainings", teamId, status, type, dateFrom, dateTo, page],
    queryFn: () => staffApi.trainings({ team_id: teamId, status, type, date_from: dateFrom, date_to: dateTo, page, page_size: PAGE_SIZE }),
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
        title="Entraînements"
        description="Planification, objectifs, exercices, présences et données physiques des séances de vos équipes."
        actions={query.data?.can_create && <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}><Plus size={16} /> Planifier une séance</button>}
      />
      <section className="panel-card table-card">
        <div className="filter-bar">
          <TeamSelect value={teamId} onChange={reset(setTeamId)} />
          <SelectInput aria-label="Statut" value={status} placeholder="Tous les statuts" options={options(trainingStatusLabels)} onChange={(e) => reset(setStatus)(e.target.value)} />
          <SelectInput aria-label="Type" value={type} placeholder="Tous les types" options={options(trainingTypeLabels)} onChange={(e) => reset(setType)(e.target.value)} />
          <input className="input" type="date" aria-label="Du" value={dateFrom} onChange={(e) => reset(setDateFrom)(e.target.value)} />
          <input className="input" type="date" aria-label="Au" value={dateTo} onChange={(e) => reset(setDateTo)(e.target.value)} />
        </div>
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement des séances">
          {query.data?.items.length === 0 ? (
            <div className="table-empty"><EmptyState title="Aucune séance" description="Aucune séance ne correspond à ces critères." /></div>
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead><tr><th>Date</th><th>Séance</th><th>Équipe</th><th>Type</th><th>Intensité</th><th>Durée</th><th>Statut</th><th>Présents</th><th>Charge totale</th></tr></thead>
                <tbody>
                  {query.data?.items.map((t) => (
                    <tr key={t.id}>
                      <td>{formatDateTime(t.starts_at)}</td>
                      <td><Link className="link-cell" to={`/staff/entrainements/${t.id}`}><strong>{t.objective ?? trainingTypeLabels[t.type]}</strong></Link> {t.is_demo && <DemoBadge />}</td>
                      <td>{t.team_name}</td>
                      <td>{trainingTypeLabels[t.type]}</td>
                      <td>{intensityLabels[t.intensity]}</td>
                      <td>{t.duration_min} min</td>
                      <td><Badge tone={statusTones[t.status]}>{trainingStatusLabels[t.status]}</Badge></td>
                      <td>{t.participants ? `${t.present}/${t.participants}` : "—"}</td>
                      <td>{dash(t.total_load)}</td>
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
        <TrainingForm
          training={null}
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            void queryClient.invalidateQueries({ queryKey: ["staff"] });
            toast.success("Séance planifiée.");
          }}
        />
      )}
    </div>
  );
}

const emptyExercise = (): Exercise => ({ name: "", duration_min: null, intensity: null, notes: null });

function TrainingForm({ training, onClose, onSaved }: { training: StaffTraining | null; onClose: () => void; onSaved: () => void }) {
  const context = useStaffContext();
  const [form, setForm] = useState({
    team_id: training?.team_id ?? context.data?.teams[0]?.id ?? "",
    starts_at: toLocalInput(training?.starts_at),
    duration_min: training?.duration_min?.toString() ?? "90",
    type: training?.type ?? ("technical" as TrainingType),
    intensity: training?.intensity ?? ("medium" as Intensity),
    objective: training?.objective ?? "",
    description: training?.description ?? "",
    location: training?.location ?? "",
  });
  const [exercises, setExercises] = useState<Exercise[]>(training?.exercises?.length ? training.exercises : []);
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));
  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        team_id: form.team_id,
        starts_at: fromLocalInput(form.starts_at),
        duration_min: toNumber(form.duration_min) ?? 0,
        type: form.type,
        intensity: form.intensity,
        objective: form.objective || null,
        description: form.description || null,
        location: form.location || null,
        exercises: exercises.filter((e) => e.name.trim()).map((e) => ({ ...e, name: e.name.trim(), notes: e.notes || null })),
      };
      return training ? staffApi.updateTraining(training.id, body) : staffApi.createTraining(body);
    },
    onSuccess: onSaved,
  });
  const errors = apiFieldErrors(mutation.error);
  function submit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate();
  }
  const patchExercise = (index: number, patch: Partial<Exercise>) => setExercises((list) => list.map((e, i) => (i === index ? { ...e, ...patch } : e)));
  return (
    <Modal
      open
      size="xl"
      title={training ? "Modifier la séance" : "Planifier une séance"}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="staff-training-form" className="btn btn-primary" disabled={mutation.isPending}>{mutation.isPending && <span className="button-spinner" />} Enregistrer</button>
        </>
      }
    >
      <form id="staff-training-form" onSubmit={submit}>
        <FormError message={mutation.error && !Object.keys(errors).length ? apiErrorMessage(mutation.error) : null} />
        <FormGrid>
          <Field label="Équipe" required error={errors.team_id}><SelectInput required value={form.team_id} options={context.teamOptions} onChange={(e) => set({ team_id: e.target.value })} /></Field>
          <Field label="Date et heure" required error={errors.starts_at}><TextInput type="datetime-local" required value={form.starts_at} onChange={(e) => set({ starts_at: e.target.value })} /></Field>
          <Field label="Durée (min)" required error={errors.duration_min}><TextInput type="number" min={15} max={240} required value={form.duration_min} onChange={(e) => set({ duration_min: e.target.value })} /></Field>
          <Field label="Type" required><SelectInput value={form.type} options={options(trainingTypeLabels)} onChange={(e) => set({ type: e.target.value as TrainingType })} /></Field>
          <Field label="Intensité" required><SelectInput value={form.intensity} options={options(intensityLabels)} onChange={(e) => set({ intensity: e.target.value as Intensity })} /></Field>
          <Field label="Lieu" error={errors.location}><TextInput maxLength={120} value={form.location} onChange={(e) => set({ location: e.target.value })} /></Field>
          <Field label="Objectif" wide error={errors.objective}><TextInput maxLength={200} value={form.objective} onChange={(e) => set({ objective: e.target.value })} /></Field>
          <Field label="Programme / consignes" wide error={errors.description}><TextArea maxLength={2000} value={form.description} onChange={(e) => set({ description: e.target.value })} /></Field>
        </FormGrid>
        <div className="form-section-title" style={{ marginTop: 14 }}>Exercices ({exercises.length}/20)</div>
        {exercises.map((exercise, index) => (
          <div key={index} className="exercise-row">
            <input className="input" placeholder="Exercice" aria-label="Nom de l’exercice" maxLength={120} value={exercise.name} onChange={(e) => patchExercise(index, { name: e.target.value })} />
            <input className="input" type="number" min={1} max={240} placeholder="Min" aria-label="Durée" value={exercise.duration_min ?? ""} onChange={(e) => patchExercise(index, { duration_min: toNumber(e.target.value) })} />
            <SelectInput aria-label="Intensité" value={exercise.intensity ?? ""} placeholder="Intensité" options={options(intensityLabels)} onChange={(e) => patchExercise(index, { intensity: (e.target.value || null) as Intensity | null })} />
            <input className="input" placeholder="Consignes" aria-label="Consignes" maxLength={300} value={exercise.notes ?? ""} onChange={(e) => patchExercise(index, { notes: e.target.value })} />
            <button type="button" className="icon-button" aria-label="Supprimer l’exercice" onClick={() => setExercises((list) => list.filter((_, i) => i !== index))}><Trash2 size={15} /></button>
          </div>
        ))}
        {exercises.length < 20 && <button type="button" className="btn btn-ghost btn-sm" onClick={() => setExercises((list) => [...list, emptyExercise()])}><Plus size={14} /> Ajouter un exercice</button>}
        {errors.exercises && <small className="field-error">{errors.exercises}</small>}
      </form>
    </Modal>
  );
}

// ------------------------------------------------------------------ fiche de seance
export function StaffTrainingDetailPage() {
  return (
    <StaffGate module="trainings">
      <TrainingDetailContent />
    </StaffGate>
  );
}

function TrainingDetailContent() {
  const { id = "" } = useParams();
  const toast = useToast();
  const queryClient = useQueryClient();
  const { can } = useStaffContext();
  const [editing, setEditing] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [importing, setImporting] = useState(false);
  const query = useQuery({ queryKey: ["staff", "training", id], queryFn: () => staffApi.training(id) });
  const session = query.data;
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["staff"] });
  };
  const cancel = useMutation({
    mutationFn: () => staffApi.updateTraining(id, { status: "cancelled" }),
    onSuccess: () => {
      setCancelling(false);
      refresh();
      toast.success("Séance annulée.");
    },
    onError: (error) => {
      setCancelling(false);
      toast.error(apiErrorMessage(error));
    },
  });
  const started = session ? new Date(session.starts_at).getTime() <= Date.now() : false;
  return (
    <div className="module-page">
      <Link to="/staff/entrainements" className="back-link"><ArrowLeft size={15} /> Entraînements</Link>
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {session && (
          <>
            <section className="panel-card detail-hero">
              <span className="report-icon"><Target size={22} /></span>
              <div className="detail-hero-copy">
                <div className="detail-hero-title">
                  <h1>{session.objective ?? trainingTypeLabels[session.type]}</h1>
                  <Badge tone={statusTones[session.status]}>{trainingStatusLabels[session.status]}</Badge>
                  {session.is_demo && <DemoBadge />}
                </div>
                <div className="hero-facts">
                  <span><CalendarDays size={14} /> {formatDateTime(session.starts_at)}</span>
                  <span><Clock size={14} /> {session.duration_min} min · {trainingTypeLabels[session.type]} · intensité {intensityLabels[session.intensity].toLowerCase()}</span>
                  <span><MapPin size={14} /> {session.location ?? "—"} · {session.team_name}</span>
                </div>
              </div>
              <div className="row-actions">
                {session.permissions.edit_session && session.status !== "cancelled" && (
                  <>
                    <button type="button" className="btn btn-ghost" onClick={() => setEditing(true)}><Pencil size={15} /> Modifier</button>
                    {session.status === "planned" && <button type="button" className="btn btn-ghost" onClick={() => setCancelling(true)}><Ban size={15} /> Annuler la séance</button>}
                  </>
                )}
                {session.permissions.edit_physical && session.status !== "cancelled" && started && (
                  <button type="button" className="btn btn-ghost" onClick={() => setImporting(true)}><FileUp size={15} /> Import GPS (CSV)</button>
                )}
                {can("view_reports") && <ExportButtons path={reportPath.training(session.id)} />}
              </div>
            </section>
            <div className="stat-strip" style={{ marginTop: 14 }}>
              <div><small>Présence</small><strong>{dash(session.summary.attendance_rate, " %")}</strong></div>
              <div><small>Présents / absents</small><strong>{dash(session.summary.present)} / {dash(session.summary.absent)}</strong></div>
              <div><small>RPE moyen</small><strong>{dash(session.summary.avg_rpe)}</strong></div>
              <div><small>Charge moyenne (sRPE)</small><strong>{dash(session.summary.avg_load)}</strong></div>
              <div><small>Distance moyenne</small><strong>{dash(session.summary.avg_distance_km, " km", 2)}</strong></div>
              <div><small>Vitesse max</small><strong>{dash(session.summary.max_speed_kmh, " km/h")}</strong></div>
              <div><small>Sprints (total)</small><strong>{dash(session.summary.total_sprints)}</strong></div>
              <div><small>FC moyenne</small><strong>{dash(session.summary.avg_heart_rate, " bpm", 0)}</strong></div>
            </div>
            <div className="staff-two" style={{ marginTop: 14 }}>
              <section className="panel-card staff-section">
                <div className="panel-heading"><div><h3><ListChecks size={15} /> Exercices</h3><p>{session.exercises?.length ?? 0} exercice(s) planifié(s)</p></div></div>
                {session.exercises?.length ? (
                  <ul className="recent-list">
                    {session.exercises.map((e, i) => (
                      <li key={i}>
                        <div><strong>{i + 1}. {e.name}</strong><small>{e.notes ?? "—"}</small></div>
                        <span>{e.duration_min ? `${e.duration_min} min` : "—"}</span>
                        {e.intensity && <Badge tone={e.intensity === "high" ? "red" : e.intensity === "medium" ? "amber" : "green"}>{intensityLabels[e.intensity]}</Badge>}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState compact title="Aucun exercice" description="Les exercices se définissent lors de la planification." />
                )}
              </section>
              <section className="panel-card staff-section">
                <div className="panel-heading"><div><h3>Programme</h3></div></div>
                <p className="detail-text" style={{ whiteSpace: "pre-wrap" }}>{session.description ?? "Aucune consigne."}</p>
              </section>
            </div>
            <AttendanceEditor session={session} onSaved={(detail) => { queryClient.setQueryData(["staff", "training", id], detail); refresh(); toast.success("Présences enregistrées."); }} />
            {editing && <TrainingForm training={session} onClose={() => setEditing(false)} onSaved={() => { setEditing(false); refresh(); toast.success("Séance mise à jour."); }} />}
            {importing && <GpsImportModal session={session} onClose={() => setImporting(false)} onApplied={(count) => { setImporting(false); refresh(); toast.success(`${count} ligne(s) importée(s).`); }} />}
            <ConfirmDialog
              open={cancelling}
              title="Annuler cette séance ?"
              message="La séance restera visible comme annulée dans les espaces ADMIN, STAFF et PLAYER. Aucune donnée n’est supprimée."
              confirmLabel="Annuler la séance"
              pending={cancel.isPending}
              onClose={() => setCancelling(false)}
              onConfirm={() => cancel.mutate()}
            />
          </>
        )}
      </QueryState>
    </div>
  );
}

const PHYSICAL: { key: keyof AttendanceRow; label: string; step?: number }[] = [
  { key: "minutes", label: "Min" },
  { key: "distance_km", label: "Dist. km", step: 0.01 },
  { key: "max_speed_kmh", label: "Vmax", step: 0.1 },
  { key: "sprints", label: "Sprints" },
  { key: "accelerations", label: "Accél." },
  { key: "rpe", label: "RPE" },
  { key: "avg_heart_rate", label: "FC moy" },
  { key: "max_heart_rate", label: "FC max" },
];

type EditRow = { player_id: string; status: AttendanceStatus | ""; values: Record<string, string> };

function AttendanceEditor({ session, onSaved }: { session: StaffTrainingDetail; onSaved: (detail: StaffTrainingDetail) => void }) {
  const toast = useToast();
  const canAttendance = session.permissions.record_attendance && session.status !== "cancelled";
  const canPhysical = session.permissions.edit_physical && session.status !== "cancelled";
  const build = (): EditRow[] =>
    session.players.map((p) => ({
      player_id: p.id,
      status: p.attendance?.status ?? "",
      values: Object.fromEntries(PHYSICAL.map((f) => [f.key, p.attendance?.[f.key as keyof typeof p.attendance] == null ? "" : String(p.attendance[f.key as keyof typeof p.attendance])])),
    }));
  const [rows, setRows] = useState<EditRow[]>(build);
  const [dirty, setDirty] = useState(false);
  useEffect(() => {
    setRows(build());
    setDirty(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session]);
  const save = useMutation({
    mutationFn: () =>
      staffApi.saveAttendance(
        session.id,
        rows
          .filter((r) => r.status)
          .map((r) => {
            const absent = r.status === "absent" || r.status === "excused";
            const row: AttendanceRow = { player_id: r.player_id, status: r.status as AttendanceStatus };
            if (!absent) {
              for (const f of PHYSICAL) {
                if (!canPhysical && f.key !== "minutes") continue;
                (row as Record<string, unknown>)[f.key] = toNumber(r.values[f.key] ?? "");
              }
            }
            return row;
          }),
      ),
    onSuccess: onSaved,
    onError: (error) => toast.error(apiErrorMessage(error)),
  });
  const setRow = (index: number, patch: Partial<EditRow>) => {
    setRows((current) => current.map((r, i) => (i === index ? { ...r, ...patch } : r)));
    setDirty(true);
  };
  const markAll = () => {
    setRows((current) => current.map((r) => (r.status ? r : { ...r, status: "present" })));
    setDirty(true);
  };
  const visible = PHYSICAL.filter((f) => canPhysical || f.key === "minutes");
  return (
    <section className="panel-card table-card" style={{ marginTop: 14 }}>
      <div className="panel-heading" style={{ padding: "14px 16px 0" }}>
        <div>
          <h3>Présences {canPhysical ? "et données physiques" : ""}</h3>
          <p>
            {canAttendance
              ? canPhysical
                ? "Données GPS et cardio saisies ou importées. Aucune donnée physique pour un joueur absent ou excusé."
                : "Votre profil enregistre les présences et les minutes ; RPE, GPS et cardio relèvent du préparateur physique."
              : "Lecture seule pour votre profil."}
          </p>
        </div>
        {canAttendance && (
          <div className="row-actions">
            <button type="button" className="btn btn-ghost" onClick={markAll}>Tous présents</button>
            <button type="button" className="btn btn-ghost" disabled={!dirty} onClick={() => { setRows(build()); setDirty(false); }}><RotateCcw size={15} /> Annuler</button>
            <button type="button" className="btn btn-primary" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>{save.isPending ? <span className="button-spinner" /> : <Save size={15} />} Enregistrer</button>
          </div>
        )}
      </div>
      <div className="table-scroll">
        <table className="data-table compact-table">
          <thead>
            <tr>
              <th className="sticky-name">Joueur</th><th>Disponibilité</th><th>Présence</th>
              {visible.map((f) => <th key={f.key}>{f.label}</th>)}
              <th>sRPE</th><th title="RPE déclaré par le joueur">RPE joueur</th>
            </tr>
          </thead>
          <tbody>
            {session.players.map((p, index) => {
              const row = rows[index];
              if (!row) return null;
              const absent = row.status === "absent" || row.status === "excused" || !row.status;
              return (
                <tr key={p.id}>
                  <td className="sticky-name"><Link className="link-cell" to={`/staff/joueurs/${p.id}`}><strong>{p.jersey_number ? `${p.jersey_number}. ` : ""}{p.first_name} {p.last_name}</strong></Link></td>
                  <td>{p.availability.status === "available" ? <Badge tone="green" dot>Disponible</Badge> : <Badge tone={p.availability.status === "limited" ? "amber" : "red"} dot>{p.availability.label}</Badge>}</td>
                  <td>
                    <select className="grid-input" aria-label={`Présence — ${p.first_name} ${p.last_name}`} disabled={!canAttendance} value={row.status} onChange={(e) => setRow(index, { status: e.target.value as AttendanceStatus | "" })}>
                      <option value="">—</option>
                      {options(attendanceLabels).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                    </select>
                  </td>
                  {visible.map((f) => (
                    <td key={f.key}>
                      <input
                        className="grid-input"
                        type="number"
                        min={0}
                        step={f.step ?? 1}
                        aria-label={`${f.label} — ${p.first_name} ${p.last_name}`}
                        disabled={!canAttendance || absent}
                        value={absent ? "" : row.values[f.key] ?? ""}
                        onChange={(e) => setRow(index, { values: { ...row.values, [f.key]: e.target.value } })}
                      />
                    </td>
                  ))}
                  <td>{dash(p.attendance?.srpe)}</td>
                  <td>{dash(p.self_rpe)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ import GPS
const stateLabels = { ok: "Valide", update: "Mise à jour", invalid: "Invalide", duplicate: "Doublon" } as const;
const stateTones = { ok: "green", update: "blue", invalid: "red", duplicate: "amber" } as const;

function GpsImportModal({ session, onClose, onApplied }: { session: StaffTrainingDetail; onClose: () => void; onApplied: (count: number) => void }) {
  const toast = useToast();
  const [csv, setCsv] = useState("");
  const [filename, setFilename] = useState("");
  const [preview, setPreview] = useState<GpsImportResult | null>(null);
  const run = useMutation({
    mutationFn: (confirm: boolean) => staffApi.gpsImport(session.id, csv, confirm),
    onSuccess: (result) => {
      if (result.applied) onApplied(result.summary.valid);
      else setPreview(result);
    },
  });
  async function readFile(file: File | undefined) {
    if (!file) return;
    if (file.size > 190_000) {
      toast.error("Fichier trop volumineux (200 Ko maximum).");
      return;
    }
    setCsv(await file.text());
    setFilename(file.name);
    setPreview(null);
  }
  async function template() {
    try {
      await downloadFile(reportPath.gpsTemplate(), { params: { session_id: session.id } });
    } catch (error) {
      toast.error(apiErrorMessage(error));
    }
  }
  return (
    <Modal
      open
      size="xl"
      title="Import GPS (CSV)"
      description={`Séance du ${formatDateTime(session.starts_at)} — ${session.team_name}`}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Fermer</button>
          {!preview ? (
            <button type="button" className="btn btn-primary" disabled={!csv || run.isPending} onClick={() => run.mutate(false)}>{run.isPending && <span className="button-spinner" />} Prévisualiser</button>
          ) : (
            <button type="button" className="btn btn-primary" disabled={!preview.summary.valid || run.isPending} onClick={() => run.mutate(true)}>
              {run.isPending && <span className="button-spinner" />} Confirmer l’import ({preview.summary.valid} ligne(s))
            </button>
          )}
        </>
      }
    >
      <FormError message={run.error ? apiErrorMessage(run.error) : null} />
      {!preview ? (
        <>
          <label className="import-drop">
            <FileUp size={22} />
            <strong>{filename || "Choisir un fichier CSV"}</strong>
            <span>Séparateur « ; » ou « , ». Colonnes : numero ou joueur, statut, minutes, distance_km, vitesse_max_kmh, sprints, accelerations, rpe, fc_moyenne, fc_max.</span>
            <input type="file" accept=".csv,text/csv" hidden onChange={(e) => void readFile(e.target.files?.[0])} />
          </label>
          <div className="row-actions" style={{ marginTop: 12 }}>
            <button type="button" className="btn btn-ghost" onClick={() => void template()}><Download size={15} /> Télécharger le modèle pré-rempli</button>
          </div>
          <p className="staff-disclaimer">Unités contrôlées : distance en km (0–20), vitesse en km/h (0–40), RPE 1–10, FC 40–230 bpm. Les joueurs doivent appartenir à l’équipe de la séance. Rien n’est enregistré avant la confirmation.</p>
        </>
      ) : (
        <>
          <div className="stat-strip">
            <div><small>Lignes</small><strong>{preview.summary.rows}</strong></div>
            <div><small>Valides</small><strong>{preview.summary.valid}</strong></div>
            <div><small>Mises à jour</small><strong>{preview.summary.updates}</strong></div>
            <div><small>Invalides</small><strong>{preview.summary.invalid}</strong></div>
            <div><small>Doublons</small><strong>{preview.summary.duplicates}</strong></div>
          </div>
          {preview.summary.unknown_columns.length > 0 && <p className="muted-note">Colonnes ignorées : {preview.summary.unknown_columns.join(", ")}</p>}
          <div className="table-scroll" style={{ marginTop: 12, maxHeight: 380 }}>
            <table className="data-table compact-table">
              <thead><tr><th>Ligne</th><th>Joueur</th><th>Statut</th><th>Min</th><th>Dist.</th><th>Vmax</th><th>Sprints</th><th>RPE</th><th>État</th><th>Erreurs</th></tr></thead>
              <tbody>
                {preview.rows.map((r) => (
                  <tr key={r.line} className={`gps-row-${r.state}`}>
                    <td>{r.line}</td>
                    <td>{r.player_name ?? "—"}</td>
                    <td>{r.status ? attendanceLabels[r.status] : "—"}</td>
                    <td>{dash(r.values.minutes)}</td>
                    <td>{dash(r.values.distance_km, "", 2)}</td>
                    <td>{dash(r.values.max_speed_kmh)}</td>
                    <td>{dash(r.values.sprints)}</td>
                    <td>{dash(r.values.rpe)}</td>
                    <td><Badge tone={stateTones[r.state]}>{stateLabels[r.state]}</Badge></td>
                    <td>{r.errors.join(" ; ") || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button type="button" className="text-button" style={{ marginTop: 10 }} onClick={() => setPreview(null)}>Choisir un autre fichier</button>
        </>
      )}
    </Modal>
  );
}
