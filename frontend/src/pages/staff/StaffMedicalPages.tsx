import { useState, type FormEvent } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CalendarClock, ClipboardList, Eye, Lock, Pencil, Plus, ShieldCheck, Stethoscope, TriangleAlert, UserCheck, UserX, Users } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { RulesNote, SectionCard } from "../../components/player/PlayerUI";
import { Disclaimer, ExportButtons, PlayerLink, StaffAvailabilityBadge, StaffGate, TeamSelect } from "../../components/staff/StaffUI";
import { Badge } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextArea, TextInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { absenceLabels, formatDate, formatDateTime, options, todayIso } from "../../lib/format";
import {
  contextLabels,
  decisionLabels,
  injuryStatusLabels,
  injuryStatusTones,
  reportPath,
  severityLabels,
  sideLabels,
  staffApi,
  useStaffContext,
  type Injury,
  type InjuryDetail,
  type InjuryStatus,
  type ReturnDecision,
  type StaffAbsence,
} from "../../lib/staffApi";
import type { AbsenceType } from "../../types";

const NON_MEDICAL = (Object.keys(absenceLabels) as AbsenceType[]).filter((t) => t !== "medical").map((t) => ({ value: t, label: absenceLabels[t] }));

// ------------------------------------------------------------------ disponibilite
export function StaffAvailabilityPage() {
  return (
    <StaffGate module="availability">
      <AvailabilityContent />
    </StaffGate>
  );
}

function AvailabilityContent() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { can } = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const [status, setStatus] = useState("");
  const [editing, setEditing] = useState<StaffAbsence | "new" | null>(null);
  const query = useQuery({ queryKey: ["staff", "availability", teamId], queryFn: () => staffApi.availability({ team_id: teamId }), placeholderData: keepPreviousData });
  const data = query.data;
  const players = (data?.players ?? []).filter((p) => !status || p.availability.status === status);
  return (
    <div className="module-page">
      <PageHeader
        eyebrow="GESTION SPORTIVE"
        title="Disponibilité"
        description="Statuts partageables de l’effectif. Le motif médical n’est jamais détaillé : seul « Raison médicale » apparaît."
        actions={
          <>
            <TeamSelect value={teamId} onChange={setTeamId} />
            {can("view_reports") && <ExportButtons path={reportPath.availability()} params={{ team_id: teamId || undefined }} />}
            {data?.can_manage && <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}><Plus size={16} /> Déclarer une absence</button>}
          </>
        }
      />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {data && (
          <div className="staff-stack">
            <div className="kpi-grid kpi-grid-4">
              <KpiCard label="Disponibles" value={data.counts.available} icon={UserCheck} tone="green" />
              <KpiCard label="En reprise" value={data.counts.limited} icon={Stethoscope} tone="amber" />
              <KpiCard label="Indisponibles" value={data.counts.unavailable} icon={UserX} tone="red" />
              <KpiCard label="Effectif" value={data.players.length} icon={Users} tone="slate" />
            </div>
            <div className="staff-two">
              <section className="panel-card table-card">
                <div className="filter-bar" style={{ padding: "12px 14px 0" }}>
                  <SelectInput aria-label="Statut" value={status} placeholder="Tous les statuts" options={[{ value: "available", label: "Disponibles" }, { value: "limited", label: "En reprise" }, { value: "unavailable", label: "Indisponibles" }]} onChange={(e) => setStatus(e.target.value)} />
                </div>
                <div className="table-scroll">
                  <table className="data-table compact-table">
                    <thead><tr><th>Joueur</th><th>Équipe</th><th>Statut</th><th>Depuis</th><th>Jusqu’au</th></tr></thead>
                    <tbody>
                      {players.map((p) => (
                        <tr key={p.id}>
                          <td><PlayerLink id={p.id} name={`${p.first_name} ${p.last_name}`} photo={p.photo} sub={p.jersey_number ? `N° ${p.jersey_number}` : undefined} /></td>
                          <td>{p.team_name}</td>
                          <td><StaffAvailabilityBadge availability={p.availability} /></td>
                          <td>{p.availability.since ? formatDate(p.availability.since) : "—"}</td>
                          <td>{p.availability.until ? formatDate(p.availability.until) : p.availability.status === "available" ? "—" : "Non fixé"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
              <SectionCard title="Historique des absences" subtitle="Absences médicales (motif non détaillé) et non médicales : suspensions, sélections, autorisations, raisons personnelles" className="staff-section">
                {data.absences.length === 0 ? <EmptyState compact title="Aucune absence" description="Aucune absence enregistrée." /> : (
                  <ul className="recent-list">
                    {data.absences.map((a) => (
                      <li key={a.id}>
                        <div>
                          <strong>{a.player_name} — {a.label}</strong>
                          <small>Du {formatDate(a.start_date)}{a.end_date ? ` au ${formatDate(a.end_date)}` : ""}{a.note ? ` · ${a.note}` : ""}</small>
                        </div>
                        <Badge tone={a.type === "medical" ? "red" : "slate"}>{a.type === "medical" ? "Médicale" : "Non médicale"}</Badge>
                        {a.is_active ? <Badge tone="amber">En cours</Badge> : <Badge tone="slate">Terminée</Badge>}
                        {a.editable && data.can_manage && <button type="button" className="icon-button" aria-label="Modifier l’absence" onClick={() => setEditing(a)}><Pencil size={14} /></button>}
                      </li>
                    ))}
                  </ul>
                )}
                <p className="muted-note" style={{ marginTop: 10 }}>
                  <Stethoscope size={13} /> Deux statuts indépendants : l’<strong>absence</strong> (disponibilité partageable, dates) et le <strong>dossier médical</strong> (suivi, réservé au staff médical).
                  Une absence médicale suit le dossier : sans date de retour future, le joueur reste indisponible jusqu’à la décision du staff médical ;
                  un dossier peut rester ouvert pour le suivi. Une date de retour dépassée ne rend jamais un joueur apte automatiquement.
                  {data.can_medical && <> Les absences médicales se gèrent depuis <Link to="/staff/blessures">les dossiers de blessure</Link>.</>}
                </p>
              </SectionCard>
            </div>
          </div>
        )}
      </QueryState>
      {editing && (
        <AbsenceModal
          absence={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            void queryClient.invalidateQueries({ queryKey: ["staff"] });
            toast.success("Absence enregistrée. Elle est visible dans les espaces ADMIN et PLAYER.");
          }}
        />
      )}
    </div>
  );
}

function usePlayerOptions() {
  const query = useQuery({ queryKey: ["staff", "players", "options", ""], queryFn: () => staffApi.players({ page_size: 100, sort: "name" }) });
  return (query.data?.items ?? []).map((p) => ({ value: p.id, label: `${p.first_name} ${p.last_name} — ${p.team_name ?? ""}` }));
}

function AbsenceModal({ absence, onClose, onSaved }: { absence: StaffAbsence | null; onClose: () => void; onSaved: () => void }) {
  const playerOptions = usePlayerOptions();
  const [form, setForm] = useState({
    player_id: absence?.player_id ?? "",
    type: (absence?.type ?? "suspension") as AbsenceType,
    start_date: absence?.start_date ?? todayIso(),
    end_date: absence?.end_date ?? "",
    note: absence?.note ?? "",
  });
  const set = (patch: Partial<typeof form>) => setForm((c) => ({ ...c, ...patch }));
  const mutation = useMutation({
    mutationFn: () => {
      const body = { ...form, end_date: form.end_date || null, note: form.note || null };
      return absence ? staffApi.updateAbsence(absence.id, { type: body.type, start_date: body.start_date, end_date: body.end_date, note: body.note }) : staffApi.createAbsence(body);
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
      title={absence ? "Modifier l’absence" : "Déclarer une absence"}
      description="Absence non médicale uniquement. Une blessure se déclare par le staff médical."
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="absence-form" className="btn btn-primary" disabled={mutation.isPending}>{mutation.isPending && <span className="button-spinner" />} Enregistrer</button>
        </>
      }
    >
      <form id="absence-form" onSubmit={submit}>
        <FormError message={mutation.error && !Object.keys(errors).length ? apiErrorMessage(mutation.error) : null} />
        <FormGrid>
          {!absence && <Field label="Joueur" required wide error={errors.player_id}><SelectInput required value={form.player_id} placeholder="Choisir un joueur" options={playerOptions} onChange={(e) => set({ player_id: e.target.value })} /></Field>}
          <Field label="Motif" required error={errors.type}><SelectInput value={form.type} options={NON_MEDICAL} onChange={(e) => set({ type: e.target.value as AbsenceType })} /></Field>
          <Field label="Début" required error={errors.start_date}><TextInput type="date" required value={form.start_date} onChange={(e) => set({ start_date: e.target.value })} /></Field>
          <Field label="Fin (incluse)" error={errors.end_date}><TextInput type="date" value={form.end_date} min={form.start_date} onChange={(e) => set({ end_date: e.target.value })} /></Field>
          <Field label="Note" wide error={errors.note}><TextInput maxLength={255} value={form.note} onChange={(e) => set({ note: e.target.value })} /></Field>
        </FormGrid>
      </form>
    </Modal>
  );
}

// ------------------------------------------------------------------ blessures
export function StaffInjuriesPage() {
  return (
    <StaffGate module="injuries">
      <InjuriesContent />
    </StaffGate>
  );
}

function InjuriesContent() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { can } = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const [status, setStatus] = useState("active");
  const [creating, setCreating] = useState(false);
  const query = useQuery({ queryKey: ["staff", "injuries", teamId, status], queryFn: () => staffApi.injuries({ team_id: teamId, status }), placeholderData: keepPreviousData });
  const data = query.data;
  return (
    <div className="module-page">
      <PageHeader
        eyebrow="SUIVI MÉDICAL"
        title="Blessures"
        description="Dossiers confidentiels réservés au staff médical. Chaque consultation et modification est tracée."
        actions={
          <>
            <TeamSelect value={teamId} onChange={setTeamId} />
            <SelectInput aria-label="Statut" value={status} options={[{ value: "active", label: "Dossiers actifs" }, { value: "", label: "Tous les dossiers" }, ...Object.entries(injuryStatusLabels).map(([value, label]) => ({ value, label }))]} onChange={(e) => setStatus(e.target.value)} />
            {can("edit_medical") && <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}><Plus size={16} /> Nouveau dossier</button>}
          </>
        }
      />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {data && (
          <div className="staff-stack">
            <div className="kpi-grid kpi-grid-5">
              <KpiCard label="Dossiers actifs" value={data.summary.active} icon={Stethoscope} tone="slate" />
              <KpiCard label="Blessés" value={data.summary.injured} icon={UserX} tone="red" />
              <KpiCard label="En réathlétisation" value={data.summary.rehab} icon={ClipboardList} tone="amber" />
              <KpiCard label="En reprise" value={data.summary.returning} icon={UserCheck} tone="blue" />
              <KpiCard label="Retours dépassés" value={data.summary.overdue} icon={TriangleAlert} tone="red" footnote={`${data.summary.days_out_total} jours d’absence cumulés`} />
            </div>
            <section className="panel-card table-card">
              {data.items.length === 0 ? <div className="table-empty"><EmptyState title="Aucun dossier" description="Aucune blessure pour ces critères." /></div> : (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead><tr><th>Joueur</th><th>Blessure</th><th>Date</th><th>Contexte</th><th>Gravité</th><th>Statut</th><th>Retour prévu</th><th title="Dossier ouvert : jours depuis la blessure. Dossier clos : jusqu’au retour effectif.">Jours d’absence</th></tr></thead>
                    <tbody>
                      {data.items.map((i) => (
                        <tr key={i.id}>
                          <td><PlayerLink id={i.player_id} name={i.player_name} sub={i.team_name} /></td>
                          <td><Link className="link-cell" to={`/staff/blessures/${i.id}`}><strong>{i.injury_type}</strong></Link><br /><small className="cell-sub">{i.body_area}{i.side ? ` · ${sideLabels[i.side]}` : ""}</small></td>
                          <td>{formatDate(i.injury_date)}</td>
                          <td>{contextLabels[i.context]}</td>
                          <td>{severityLabels[i.severity]}</td>
                          <td><Badge tone={injuryStatusTones[i.status]}>{i.status_label}</Badge></td>
                          <td>
                            {i.actual_return_date ? `Revenu le ${formatDate(i.actual_return_date)}` : i.expected_return_date ? formatDate(i.expected_return_date) : "Non renseigné"}{" "}
                            {i.overdue ? <Badge tone="red">Dépassé de {i.overdue_days ?? "?"} j</Badge> : i.days_until_return != null ? <small className="cell-sub">dans {i.days_until_return} j</small> : null}
                          </td>
                          <td>{i.days_out} j{i.status !== "fit" && <small className="cell-sub">en cours</small>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
            <Disclaimer>Aucun diagnostic automatique : les informations sont saisies et validées par le staff médical. Les autres profils ne voient que le statut partageable (« Raison médicale », « En reprise »).</Disclaimer>
            <RulesNote rules={data.rules} />
          </div>
        )}
      </QueryState>
      {creating && (
        <InjuryModal
          injury={null}
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            void queryClient.invalidateQueries({ queryKey: ["staff"] });
            toast.success("Dossier créé. Le joueur apparaît indisponible (raison médicale).");
          }}
        />
      )}
    </div>
  );
}

function InjuryModal({ injury, onClose, onSaved }: { injury: InjuryDetail | null; onClose: () => void; onSaved: () => void }) {
  const playerOptions = usePlayerOptions();
  const [form, setForm] = useState({
    player_id: injury?.player_id ?? "",
    injury_date: injury?.injury_date ?? todayIso(),
    injury_type: injury?.injury_type ?? "",
    body_area: injury?.body_area ?? "",
    side: injury?.side ?? "",
    mechanism: injury?.mechanism ?? "",
    context: injury?.context ?? "training",
    severity: injury?.severity ?? "minor",
    status: (injury?.status ?? "injured") as InjuryStatus,
    expected_return_date: injury?.expected_return_date ?? "",
    confidential_notes: injury?.confidential_notes ?? "",
  });
  const set = (patch: Partial<typeof form>) => setForm((c) => ({ ...c, ...patch }));
  const mutation = useMutation({
    mutationFn: () => {
      const common = {
        injury_type: form.injury_type,
        body_area: form.body_area,
        side: (form.side || null) as Injury["side"],
        mechanism: form.mechanism || null,
        context: form.context as Injury["context"],
        severity: form.severity as Injury["severity"],
        expected_return_date: form.expected_return_date || null,
        confidential_notes: form.confidential_notes || null,
      };
      return injury
        ? staffApi.updateInjury(injury.id, common)
        : staffApi.createInjury({ ...common, player_id: form.player_id, injury_date: form.injury_date, status: form.status });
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
      title={injury ? "Modifier le dossier" : "Nouveau dossier de blessure"}
      description="Informations confidentielles : seules les personnes du staff médical y ont accès."
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="injury-form" className="btn btn-primary" disabled={mutation.isPending}>{mutation.isPending && <span className="button-spinner" />} Enregistrer</button>
        </>
      }
    >
      <form id="injury-form" onSubmit={submit}>
        <FormError message={mutation.error && !Object.keys(errors).length ? apiErrorMessage(mutation.error) : null} />
        <FormGrid>
          {!injury && (
            <>
              <Field label="Joueur" required wide error={errors.player_id}><SelectInput required value={form.player_id} placeholder="Choisir un joueur" options={playerOptions} onChange={(e) => set({ player_id: e.target.value })} /></Field>
              <Field label="Date de la blessure" required error={errors.injury_date}><TextInput type="date" required max={todayIso()} value={form.injury_date} onChange={(e) => set({ injury_date: e.target.value })} /></Field>
              <Field label="Statut initial" required><SelectInput value={form.status} options={Object.entries(injuryStatusLabels).filter(([v]) => v !== "fit").map(([value, label]) => ({ value, label }))} onChange={(e) => set({ status: e.target.value as InjuryStatus })} /></Field>
            </>
          )}
          <Field label="Type de blessure" required error={errors.injury_type}><TextInput required minLength={2} maxLength={80} value={form.injury_type} onChange={(e) => set({ injury_type: e.target.value })} /></Field>
          <Field label="Zone corporelle" required error={errors.body_area}><TextInput required minLength={2} maxLength={80} value={form.body_area} onChange={(e) => set({ body_area: e.target.value })} /></Field>
          <Field label="Côté"><SelectInput value={form.side} placeholder="Non précisé" options={options(sideLabels)} onChange={(e) => set({ side: e.target.value })} /></Field>
          <Field label="Contexte" required><SelectInput value={form.context} options={options(contextLabels)} onChange={(e) => set({ context: e.target.value as Injury["context"] })} /></Field>
          <Field label="Gravité" required hint="Légère ≤ 7 j · modérée 8–28 j · sévère > 28 j"><SelectInput value={form.severity} options={options(severityLabels)} onChange={(e) => set({ severity: e.target.value as Injury["severity"] })} /></Field>
          <Field label="Retour prévu" error={errors.expected_return_date}><TextInput type="date" value={form.expected_return_date} onChange={(e) => set({ expected_return_date: e.target.value })} /></Field>
          <Field label="Mécanisme" wide error={errors.mechanism}><TextInput maxLength={160} value={form.mechanism} onChange={(e) => set({ mechanism: e.target.value })} /></Field>
          <Field label="Observations confidentielles" wide error={errors.confidential_notes}><TextArea rows={4} maxLength={4000} value={form.confidential_notes} onChange={(e) => set({ confidential_notes: e.target.value })} /></Field>
        </FormGrid>
      </form>
    </Modal>
  );
}

export function StaffInjuryDetailPage() {
  return (
    <StaffGate module="injuries">
      <InjuryDetailContent />
    </StaffGate>
  );
}

function InjuryDetailContent() {
  const { id = "" } = useParams();
  const toast = useToast();
  const queryClient = useQueryClient();
  const { can } = useStaffContext();
  const [editing, setEditing] = useState(false);
  const query = useQuery({ queryKey: ["staff", "injury", id], queryFn: () => staffApi.injury(id) });
  const injury = query.data;
  const canEdit = can("edit_medical");
  return (
    <div className="module-page">
      <Link to="/staff/blessures" className="back-link"><ArrowLeft size={15} /> Blessures</Link>
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {injury && (
          <>
            <section className="panel-card detail-hero">
              <span className="report-icon"><Stethoscope size={22} /></span>
              <div className="detail-hero-copy">
                <div className="detail-hero-title">
                  <h1>{injury.injury_type} — {injury.body_area}</h1>
                  <Badge tone={injuryStatusTones[injury.status]}>{injury.status_label}</Badge>
                  {injury.overdue && <Badge tone="red">Retour prévu dépassé de {injury.overdue_days ?? "?"} j — dossier à revoir</Badge>}
                </div>
                <p><Link to={`/staff/joueurs/${injury.player_id}`}>{injury.player_name}</Link> · {injury.team_name}</p>
                <div className="hero-facts">
                  <span><CalendarClock size={14} /> Le {formatDate(injury.injury_date)} ({contextLabels[injury.context].toLowerCase()})</span>
                  <span>Gravité {severityLabels[injury.severity].toLowerCase()}</span>
                  <span>{injury.side ? sideLabels[injury.side] : "Côté non précisé"}</span>
                  <span>{injury.days_out} jour(s) d’absence{injury.status !== "fit" ? " (en cours)" : ""}</span>
                  <span>Retour prévu : {injury.expected_return_date ? formatDate(injury.expected_return_date) : "—"}{injury.actual_return_date ? ` · effectif le ${formatDate(injury.actual_return_date)}` : ""}</span>
                </div>
              </div>
              {canEdit && <button type="button" className="btn btn-ghost" onClick={() => setEditing(true)}><Pencil size={15} /> Modifier</button>}
            </section>
            <div className="staff-two" style={{ marginTop: 14 }}>
              <SectionCard title="Suivi et étapes de reprise" icon={<ClipboardList size={15} />} subtitle="Historique horodaté des étapes et décisions" className="staff-section">
                {injury.updates.length === 0 ? <EmptyState compact title="Aucun suivi" description="Aucune étape enregistrée." /> : (
                  <ul className="timeline">
                    {injury.updates.map((u) => (
                      <li key={u.id}>
                        <strong>{formatDate(u.update_date)} — {u.stage_label}</strong>
                        {u.return_decision_label && <> <Badge tone={u.return_decision === "cleared_match" ? "green" : u.return_decision === "cleared_training" ? "blue" : "red"}>{u.return_decision_label}</Badge></>}
                        {u.note && <p>{u.note}</p>}
                        <small>{u.decided_by ? `Décision : ${u.decided_by} · ` : ""}saisi le {formatDateTime(u.created_at)}</small>
                      </li>
                    ))}
                  </ul>
                )}
              </SectionCard>
              <div className="staff-stack">
                <SectionCard title="Observations confidentielles" icon={<Lock size={15} />} subtitle="Jamais partagées avec l’ADMIN, les autres profils ni le joueur" className="staff-section">
                  <div className="confidential-box">{injury.confidential_notes ?? "Aucune observation."}</div>
                  {injury.mechanism && <p className="muted-note" style={{ marginTop: 8 }}>Mécanisme : {injury.mechanism}</p>}
                </SectionCard>
                {canEdit && injury.status !== "fit" && (
                  <FollowUpForm
                    injury={injury}
                    onSaved={(detail) => {
                      queryClient.setQueryData(["staff", "injury", id], detail);
                      void queryClient.invalidateQueries({ queryKey: ["staff"] });
                      toast.success("Étape de suivi enregistrée.");
                    }}
                  />
                )}
              </div>
            </div>
            {editing && (
              <InjuryModal
                injury={injury}
                onClose={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  void queryClient.invalidateQueries({ queryKey: ["staff"] });
                  toast.success("Dossier mis à jour.");
                }}
              />
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}

function FollowUpForm({ injury, onSaved }: { injury: InjuryDetail; onSaved: (detail: InjuryDetail) => void }) {
  const [form, setForm] = useState({ update_date: todayIso(), stage: injury.status as InjuryStatus, note: "", return_decision: "", decided_by: "" });
  const set = (patch: Partial<typeof form>) => setForm((c) => ({ ...c, ...patch }));
  const mutation = useMutation({
    mutationFn: () =>
      staffApi.addInjuryUpdate(injury.id, {
        update_date: form.update_date,
        stage: form.stage,
        note: form.note || null,
        return_decision: (form.return_decision || null) as ReturnDecision | null,
        decided_by: form.decided_by || null,
      }),
    onSuccess: (detail) => {
      setForm({ update_date: todayIso(), stage: detail.status, note: "", return_decision: "", decided_by: "" });
      onSaved(detail);
    },
  });
  const errors = apiFieldErrors(mutation.error);
  function submit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate();
  }
  return (
    <SectionCard title="Ajouter une étape de suivi" icon={<ShieldCheck size={15} />} subtitle="Une décision de retour doit indiquer qui l’a prise" className="staff-section">
      <form onSubmit={submit} className="stack-form" style={{ marginTop: 10 }}>
        <FormError message={mutation.error && !Object.keys(errors).length ? apiErrorMessage(mutation.error) : null} />
        <FormGrid>
          <Field label="Date" required error={errors.update_date}><TextInput type="date" required max={todayIso()} value={form.update_date} onChange={(e) => set({ update_date: e.target.value })} /></Field>
          <Field label="Étape" required><SelectInput value={form.stage} options={Object.entries(injuryStatusLabels).map(([value, label]) => ({ value, label }))} onChange={(e) => set({ stage: e.target.value as InjuryStatus })} /></Field>
          <Field label="Décision de retour" hint="« Autorisé à jouer » clôt le dossier (apte)"><SelectInput value={form.return_decision} placeholder="Aucune décision" options={options(decisionLabels)} onChange={(e) => set({ return_decision: e.target.value })} /></Field>
          <Field label="Décision prise par" required={Boolean(form.return_decision)} error={errors.decided_by}><TextInput maxLength={120} required={Boolean(form.return_decision)} value={form.decided_by} onChange={(e) => set({ decided_by: e.target.value })} /></Field>
          <Field label="Note de suivi (confidentielle)" wide error={errors.note}><TextArea maxLength={4000} value={form.note} onChange={(e) => set({ note: e.target.value })} /></Field>
        </FormGrid>
        <div className="form-actions"><button type="submit" className="btn btn-primary" disabled={mutation.isPending}>{mutation.isPending && <span className="button-spinner" />} Enregistrer l’étape</button></div>
      </form>
    </SectionCard>
  );
}

// ------------------------------------------------------------------ suivi medical (tableau de bord + journal)
export function StaffMedicalPage() {
  return (
    <StaffGate module="medical">
      <MedicalContent />
    </StaffGate>
  );
}

function MedicalContent() {
  const [teamId, setTeamId] = useState("");
  const injuries = useQuery({ queryKey: ["staff", "injuries", teamId, "active"], queryFn: () => staffApi.injuries({ team_id: teamId, status: "active" }) });
  const audit = useQuery({ queryKey: ["staff", "medical-audit"], queryFn: staffApi.audit });
  const items = injuries.data?.items ?? [];
  const columns: InjuryStatus[] = ["injured", "rehab", "return_to_training"];
  const upcoming = items.filter((i) => i.expected_return_date && !i.overdue).sort((a, b) => (a.expected_return_date! < b.expected_return_date! ? -1 : 1));
  return (
    <div className="module-page">
      <PageHeader eyebrow="SUIVI MÉDICAL" title="Suivi médical" description="Étapes de reprise, retours prévus, relances et journal des accès aux données médicales." actions={<TeamSelect value={teamId} onChange={setTeamId} />} />
      <QueryState isLoading={injuries.isLoading} error={injuries.error} onRetry={() => void injuries.refetch()}>
        <div className="staff-stack">
          <div className="dashboard-columns">
            {columns.map((stage) => {
              const list = items.filter((i) => i.status === stage);
              return (
                <SectionCard key={stage} title={injuryStatusLabels[stage]} subtitle={`${list.length} joueur(s)`} className="list-card">
                  {list.length === 0 ? <EmptyState compact title="Aucun joueur" description="Aucun dossier à cette étape." /> : (
                    <ul className="recent-list">
                      {list.map((i) => (
                        <li key={i.id}>
                          <div>
                            <Link to={`/staff/blessures/${i.id}`}><strong>{i.player_name}</strong></Link>
                            <small>{i.injury_type} · {i.days_out} j · retour {i.expected_return_date ? formatDate(i.expected_return_date) : "non fixé"}</small>
                          </div>
                          {i.overdue ? <Badge tone="red">Dépassé de {i.overdue_days ?? "?"} j</Badge> : i.days_until_return != null ? <Badge tone="blue">J-{i.days_until_return}</Badge> : null}
                        </li>
                      ))}
                    </ul>
                  )}
                </SectionCard>
              );
            })}
          </div>
          <div className="staff-two">
            <SectionCard title="Échéances de retour" icon={<CalendarClock size={15} />} subtitle="Prochaines échéances (futures), puis échéances dépassées à revoir" className="staff-section">
              <div className="cal-list-day">Prochaines échéances</div>
              {upcoming.length === 0 ? <EmptyState compact title="Aucune échéance future" description="Aucune date de retour à venir." /> : (
                <ul className="recent-list">
                  {upcoming.map((i) => (
                    <li key={i.id}>
                      <div><Link to={`/staff/blessures/${i.id}`}><strong>{i.player_name}</strong></Link><small>{i.team_name} · {i.status_label}</small></div>
                      <Badge tone="blue">{formatDate(i.expected_return_date!)} · J-{i.days_until_return ?? "?"}</Badge>
                    </li>
                  ))}
                </ul>
              )}
              {items.some((i) => i.overdue) && (
                <>
                  <div className="cal-list-day">Échéances dépassées (dossier encore ouvert)</div>
                  <ul className="recent-list">
                    {items.filter((i) => i.overdue).map((i) => (
                      <li key={i.id}><div><Link to={`/staff/blessures/${i.id}`}><strong>{i.player_name}</strong></Link><small>Retour prévu le {formatDate(i.expected_return_date!)}, dépassé de {i.overdue_days ?? "?"} jour(s) — étape à mettre à jour (aucune aptitude automatique)</small></div><Badge tone="red">À revoir</Badge></li>
                    ))}
                  </ul>
                </>
              )}
            </SectionCard>
            <SectionCard title="Journal des accès" icon={<Eye size={15} />} subtitle="Traçabilité des consultations et modifications des données médicales" className="staff-section">
              <QueryState isLoading={audit.isLoading} error={audit.error}>
                {audit.data?.length === 0 ? <EmptyState compact title="Journal vide" description="Aucun accès enregistré." /> : (
                  <div className="table-scroll medical-log-scroll" style={{ maxHeight: 380 }}>
                    <table className="data-table compact-table medical-log">
                      <thead><tr><th>Date</th><th>Utilisateur</th><th>Action</th><th>Joueur</th></tr></thead>
                      <tbody>
                        {audit.data?.slice(0, 80).map((a) => (
                          <tr key={a.id}>
                            <td>{formatDateTime(a.created_at)}</td>
                            <td>{a.user_email ?? "—"}</td>
                            <td title={a.detail ?? undefined}>{a.detail ?? a.action}</td>
                            <td>{a.player_name ?? "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </QueryState>
            </SectionCard>
          </div>
          <Disclaimer>Aucune décision ni diagnostic n’est produit automatiquement. Les décisions de retour sont saisies par le staff médical, avec leur auteur.</Disclaimer>
        </div>
      </QueryState>
    </div>
  );
}
