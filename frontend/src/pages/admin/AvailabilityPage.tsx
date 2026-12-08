import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarCheck, HeartPulse, Lock, Plus, ShieldCheck, UserX } from "lucide-react";
import { Link } from "react-router-dom";
import { Avatar } from "../../components/ui/Avatar";
import { Badge } from "../../components/ui/Badge";
import { Chart, tooltipStyle } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { Tabs } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { useTeamOptions } from "../../hooks/useAdminOptions";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { absenceLabels, formatDate, formatPercent, positionLabels, todayIso } from "../../lib/format";
import type { Absence, AbsenceType } from "../../types";
import { AvailabilityBadge } from "./PlayersPage";

/** L'administrateur ne declare pas d'indisponibilite medicale (reservee au staff medical). */
const ADMIN_ABSENCE_TYPES: AbsenceType[] = ["suspension", "authorized", "international", "personal"];

export function AvailabilityPage() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { options: teamOptions } = useTeamOptions();
  const [teamId, setTeamId] = useState("");
  const [tab, setTab] = useState<"players" | "absences">("players");
  const [activeOnly, setActiveOnly] = useState(true);
  const [creating, setCreating] = useState(false);
  const [closing, setClosing] = useState<Absence | null>(null);

  const summary = useQuery({ queryKey: ["availability", "summary", teamId], queryFn: () => adminApi.availability({ team_id: teamId }) });
  const absences = useQuery({
    queryKey: ["availability", "absences", teamId, activeOnly],
    queryFn: () => adminApi.absences({ team_id: teamId, active_only: activeOnly }),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["availability"] });
    void queryClient.invalidateQueries({ queryKey: ["players"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const data = summary.data;
  const reasons = data ? (Object.entries(data.by_reason) as [AbsenceType, number][]).filter(([, count]) => count > 0) : [];
  const pieOption = {
    tooltip: { ...tooltipStyle, trigger: "item" as const },
    legend: { bottom: 0, textStyle: { color: "#64748B" } },
    series: [{
      type: "pie" as const,
      radius: ["52%", "74%"],
      center: ["50%", "44%"],
      label: { show: false },
      itemStyle: { borderColor: "#FFFFFF", borderWidth: 2 },
      data: [
        { name: "Disponibles", value: data?.available ?? 0, itemStyle: { color: "#10B981" } },
        ...reasons.map(([reason, count], i) => ({
          name: absenceLabels[reason],
          value: count,
          itemStyle: { color: ["#EF4444", "#F59E0B", "#3B82F6", "#8B5CF6", "#64748B"][i % 5] },
        })),
      ],
    }],
  };

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="ANALYSE"
        title="Disponibilité"
        description="Disponibilité de l’effectif et absences. Les détails médicaux restent confidentiels et ne sont pas visibles par l’administration."
        actions={<button type="button" className="btn btn-primary" onClick={() => setCreating(true)}><Plus size={16} /> Déclarer une absence</button>}
      />
      <section className="panel-card filter-bar filter-bar-standalone">
        <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes les équipes" options={teamOptions} onChange={(e) => setTeamId(e.target.value)} />
        <span className="confidential"><Lock size={14} /> Motifs médicaux masqués (confidentialité)</span>
      </section>

      <QueryState isLoading={summary.isLoading} error={summary.error} onRetry={() => void summary.refetch()} label="Calcul de la disponibilité">
        {data && (
          <>
            <div className="kpi-grid">
              <KpiCard label="Taux de disponibilité" value={formatPercent(data.availability_rate)} icon={ShieldCheck} footnote={`${data.total} joueurs actifs`} />
              <KpiCard label="Joueurs disponibles" value={data.available} icon={CalendarCheck} tone="blue" />
              <KpiCard label="Joueurs indisponibles" value={data.unavailable} icon={UserX} tone="red" />
              <KpiCard label="Indisponibilités médicales" value={data.by_reason.medical ?? 0} icon={HeartPulse} tone="amber" footnote="Détails réservés au staff médical" />
            </div>
            <div className="chart-grid">
              <section className="panel-card chart-card">
                <div className="chart-card-head"><div><h3>Répartition</h3><p>Disponibles et motifs d’indisponibilité</p></div></div>
                {data.total ? <Chart option={pieOption} height={300} /> : <EmptyState compact title="Aucun joueur" description="Aucun joueur actif pour ce filtre." />}
              </section>
              <section className="panel-card chart-card">
                <div className="chart-card-head"><div><h3>Motifs d’indisponibilité</h3><p>Absences en cours</p></div></div>
                <ul className="reason-list">
                  {(Object.keys(absenceLabels) as AbsenceType[]).map((reason) => (
                    <li key={reason}>
                      <span>{absenceLabels[reason]}{reason === "medical" && <Lock size={12} />}</span>
                      <div className="reason-bar"><span style={{ width: `${data.unavailable ? (data.by_reason[reason] / data.unavailable) * 100 : 0}%` }} /></div>
                      <strong>{data.by_reason[reason]}</strong>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          </>
        )}
      </QueryState>

      <section className="panel-card table-card">
        <div className="table-toolbar">
          <Tabs value={tab} onChange={setTab} tabs={[{ value: "players", label: "État de l’effectif" }, { value: "absences", label: "Absences" }]} />
          {tab === "absences" && (
            <label className="toggle-check"><input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} /> En cours uniquement</label>
          )}
        </div>
        {tab === "players" ? (
          !data?.players.length ? (
            <EmptyState title="Aucun joueur" description="Aucun joueur actif pour ce filtre." />
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead><tr><th>Joueur</th><th>Équipe</th><th>Poste</th><th>Statut</th><th>Retour prévu</th></tr></thead>
                <tbody>
                  {data.players.map((p) => (
                    <tr key={p.id}>
                      <td><div className="identity-cell"><Avatar name={`${p.first_name} ${p.last_name}`} src={p.photo} size="sm" /><Link className="link-cell" to={`/admin/joueurs/${p.id}`}><strong>{p.first_name} {p.last_name}</strong></Link></div></td>
                      <td>{p.team_name ?? "—"}</td>
                      <td>{positionLabels[p.primary_position]}</td>
                      <td><AvailabilityBadge player={p} /></td>
                      <td>{p.availability.status === "unavailable" ? (p.availability.until ? formatDate(p.availability.until) : "Non définie") : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : (
          <QueryState isLoading={absences.isLoading} error={absences.error} label="Chargement des absences">
            {!absences.data?.length ? (
              <EmptyState title="Aucune absence" description={activeOnly ? "Aucune absence en cours." : "Aucune absence enregistrée."} />
            ) : (
              <div className="table-scroll">
                <table className="data-table">
                  <thead><tr><th>Joueur</th><th>Équipe</th><th>Motif</th><th>Début</th><th>Fin</th><th>Note</th><th>État</th><th className="actions-col">Actions</th></tr></thead>
                  <tbody>
                    {absences.data.map((a) => (
                      <tr key={a.id}>
                        <td><Link className="link-cell" to={`/admin/joueurs/${a.player_id}`}><strong>{a.player_name}</strong></Link></td>
                        <td>{a.team_name ?? "—"}</td>
                        <td><Badge tone={a.type === "medical" ? "red" : "amber"}>{absenceLabels[a.type]}</Badge></td>
                        <td>{formatDate(a.start_date)}</td>
                        <td>{a.end_date ? formatDate(a.end_date) : "Non définie"}</td>
                        <td>{a.confidential ? <span className="confidential"><Lock size={12} /> Confidentiel</span> : a.note ?? "—"}</td>
                        <td><Badge tone={a.is_active ? "red" : "slate"} dot>{a.is_active ? "En cours" : "Terminée"}</Badge></td>
                        <td>
                          {a.confidential ? (
                            <span className="cell-sub">Staff médical</span>
                          ) : a.is_active ? (
                            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setClosing(a)}>Clôturer</button>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </QueryState>
        )}
      </section>

      {creating && (
        <AbsenceFormModal
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            invalidate();
            toast.success("Absence enregistrée.");
          }}
        />
      )}
      {closing && (
        <CloseAbsenceModal
          absence={closing}
          onClose={() => setClosing(null)}
          onSaved={() => {
            setClosing(null);
            invalidate();
            toast.success("Date de fin enregistrée.");
          }}
        />
      )}
    </div>
  );
}

function AbsenceFormModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const players = useQuery({ queryKey: ["players", "all-active"], queryFn: () => adminApi.players({ page_size: 200 }) });
  const [form, setForm] = useState({ player_id: "", type: "authorized" as AbsenceType, start_date: todayIso(), end_date: "", note: "" });
  const mutation = useMutation({
    mutationFn: () => adminApi.createAbsence({ ...form, end_date: form.end_date || null, note: form.note || null }),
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
      title="Déclarer une absence"
      description="Les indisponibilités médicales sont déclarées uniquement par le staff médical."
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="absence-form" className="btn btn-primary" disabled={mutation.isPending}>{mutation.isPending && <span className="button-spinner" />} Enregistrer</button>
        </>
      }
    >
      <form id="absence-form" onSubmit={submit}>
        <FormGrid>
          <Field label="Joueur" required wide error={errors.player_id}>
            <SelectInput
              required
              value={form.player_id}
              placeholder={players.isLoading ? "Chargement…" : "Choisir un joueur"}
              options={(players.data?.items ?? []).map((p) => ({ value: p.id, label: `${p.first_name} ${p.last_name}${p.team_name ? ` · ${p.team_name}` : ""}` }))}
              onChange={(e) => setForm({ ...form, player_id: e.target.value })}
            />
          </Field>
          <Field label="Motif" required>
            <SelectInput value={form.type} options={ADMIN_ABSENCE_TYPES.map((t) => ({ value: t, label: absenceLabels[t] }))} onChange={(e) => setForm({ ...form, type: e.target.value as AbsenceType })} />
          </Field>
          <Field label="Date de début" required error={errors.start_date}><TextInput type="date" required value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></Field>
          <Field label="Date de fin" hint="Laisser vide si inconnue." error={errors.end_date}><TextInput type="date" min={form.start_date} value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} /></Field>
          <Field label="Note" error={errors.note}><TextInput maxLength={255} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></Field>
        </FormGrid>
        <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}

function CloseAbsenceModal({ absence, onClose, onSaved }: { absence: Absence; onClose: () => void; onSaved: () => void }) {
  const [endDate, setEndDate] = useState(todayIso() < absence.start_date ? absence.start_date : todayIso());
  const mutation = useMutation({ mutationFn: () => adminApi.updateAbsence(absence.id, { end_date: endDate }), onSuccess: onSaved });
  return (
    <Modal
      open
      size="sm"
      title="Clôturer l’absence"
      description={`${absence.player_name} · ${absenceLabels[absence.type]} depuis le ${formatDate(absence.start_date)}`}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="button" className="btn btn-primary" disabled={mutation.isPending || !endDate} onClick={() => mutation.mutate()}>{mutation.isPending && <span className="button-spinner" />} Enregistrer</button>
        </>
      }
    >
      <Field label="Date de fin" required><TextInput type="date" min={absence.start_date} value={endDate} onChange={(e) => setEndDate(e.target.value)} /></Field>
      <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
    </Modal>
  );
}
