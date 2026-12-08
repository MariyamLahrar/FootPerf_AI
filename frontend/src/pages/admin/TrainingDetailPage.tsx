import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Pencil, RotateCcw, Save, Trash2, UsersRound } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { Badge, DemoBadge } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { QueryState } from "../../components/ui/QueryState";
import { useToast } from "../../components/ui/Toast";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage } from "../../lib/api";
import {
  attendanceLabels,
  formatDateTime,
  formatNumber,
  formatPercent,
  intensityLabels,
  options,
  positionLabels,
  trainingStatusLabels,
  trainingTypeLabels,
} from "../../lib/format";
import type { AttendanceInput, AttendanceStatus } from "../../types";
import { TrainingFormModal, trainingStatusTones } from "./TrainingsPage";

type PhysicalKey = "minutes" | "distance_km" | "max_speed_kmh" | "sprints" | "accelerations" | "rpe";
const PHYSICAL: { key: PhysicalKey; label: string; title: string; step: number; max: number }[] = [
  { key: "minutes", label: "Min", title: "Minutes effectuées (vide = durée de la séance)", step: 1, max: 240 },
  { key: "distance_km", label: "Dist. km", title: "Distance parcourue (km)", step: 0.01, max: 20 },
  { key: "max_speed_kmh", label: "V. max", title: "Vitesse maximale (km/h)", step: 0.1, max: 40 },
  { key: "sprints", label: "Sprints", title: "Nombre de sprints", step: 1, max: 150 },
  { key: "accelerations", label: "Accél.", title: "Accélérations", step: 1, max: 300 },
  { key: "rpe", label: "RPE", title: "Effort perçu (1 à 10)", step: 1, max: 10 },
];
const present = (status: AttendanceStatus) => status === "present" || status === "late";

export function TrainingDetailPage() {
  const { id = "" } = useParams();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [rows, setRows] = useState<AttendanceInput[]>([]);
  const [dirty, setDirty] = useState(false);
  const query = useQuery({ queryKey: ["training", id], queryFn: () => adminApi.training(id) });
  const session = query.data;
  const roster = useQuery({
    queryKey: ["players", "roster", session?.team_id],
    queryFn: () => adminApi.players({ team_id: session!.team_id, page_size: 200 }),
    enabled: Boolean(session?.team_id),
  });

  useEffect(() => {
    if (session) {
      setRows(session.attendance.map(({ player_name: _n, jersey_number: _j, primary_position: _p, srpe: _s, ...row }) => row));
      setDirty(false);
    }
  }, [session]);

  const players = useMemo(() => new Map((roster.data?.items ?? []).map((p) => [p.id, p])), [roster.data]);
  const missing = (roster.data?.items ?? []).filter((p) => !rows.some((r) => r.player_id === p.id));
  const cancelled = session?.status === "cancelled";

  const save = useMutation({
    mutationFn: () => adminApi.saveAttendance(id, rows),
    onSuccess: (detail) => {
      queryClient.setQueryData(["training", id], detail);
      void queryClient.invalidateQueries({ queryKey: ["trainings"] });
      void queryClient.invalidateQueries({ queryKey: ["player"] });
      toast.success("Présences et données physiques enregistrées.");
    },
    onError: (error) => toast.error(apiErrorMessage(error)),
  });

  function update(index: number, patch: Partial<AttendanceInput>) {
    setRows((current) =>
      current.map((row, i) => {
        if (i !== index) return row;
        const next = { ...row, ...patch };
        if (!present(next.status)) {
          return { ...next, minutes: null, distance_km: null, max_speed_kmh: null, sprints: null, accelerations: null, rpe: null };
        }
        return next;
      }),
    );
    setDirty(true);
  }

  function addPlayers() {
    setRows((current) => [
      ...current,
      ...missing.map((p) => ({
        player_id: p.id,
        status: (p.availability.status === "available" ? "present" : "excused") as AttendanceStatus,
        minutes: null, distance_km: null, max_speed_kmh: null, sprints: null, accelerations: null, rpe: null,
      })),
    ]);
    setDirty(true);
  }

  const liveLoad = (row: AttendanceInput) =>
    present(row.status) && row.rpe ? row.rpe * (row.minutes ?? session?.duration_min ?? 0) : null;

  return (
    <div className="module-page">
      <Link to="/admin/entrainements" className="back-link"><ArrowLeft size={15} /> Tous les entraînements</Link>
      <QueryState isLoading={query.isLoading} error={query.error} label="Chargement de la séance">
        {session && (
          <>
            <section className="panel-card detail-hero">
              <div className="detail-hero-copy">
                <div className="detail-hero-title">
                  <h1>{trainingTypeLabels[session.type]} · {session.team_name}</h1>
                  <Badge tone={trainingStatusTones[session.status]} dot>{trainingStatusLabels[session.status]}</Badge>
                  {session.is_demo && <DemoBadge />}
                  {session.archived_at && <Badge tone="slate">Archivée</Badge>}
                </div>
                <p>{formatDateTime(session.starts_at)} · {session.duration_min} min · intensité {intensityLabels[session.intensity].toLowerCase()}{session.location ? ` · ${session.location}` : ""}</p>
                {session.objective && <p className="detail-hero-description"><strong>Objectif :</strong> {session.objective}</p>}
                {session.description && <p className="detail-hero-description">{session.description}</p>}
              </div>
              <div className="detail-hero-actions">
                <button type="button" className="btn btn-primary" onClick={() => setEditing(true)}><Pencil size={16} /> Modifier</button>
              </div>
            </section>

            <div className="stat-strip">
              <div><small>Taux de présence</small><strong>{formatPercent(session.summary.attendance_rate)}</strong></div>
              <div><small>Présents / absents</small><strong>{session.summary.present ?? 0} / {session.summary.absent ?? 0}</strong></div>
              <div><small>RPE moyen</small><strong>{formatNumber(session.summary.avg_rpe, 1)}</strong></div>
              <div><small>Distance moyenne</small><strong>{session.summary.avg_distance_km != null ? `${formatNumber(session.summary.avg_distance_km, 1)} km` : "—"}</strong></div>
              <div><small>Vitesse max</small><strong>{session.summary.max_speed_kmh != null ? `${formatNumber(session.summary.max_speed_kmh, 1)} km/h` : "—"}</strong></div>
              <div><small>Charge moyenne (sRPE)</small><strong>{session.summary.avg_load != null ? `${formatNumber(session.summary.avg_load)} UA` : "—"}</strong></div>
            </div>

            <section className="panel-card table-card">
              <div className="table-toolbar">
                <div>
                  <h3>Présences et données physiques</h3>
                  <p>sRPE = RPE × minutes (charge d’entraînement en unités arbitraires)</p>
                </div>
                <div className="toolbar-actions">
                  <button type="button" className="btn btn-ghost btn-sm" disabled={missing.length === 0 || cancelled} onClick={addPlayers}>
                    <UsersRound size={14} /> {missing.length ? `Ajouter l’effectif (${missing.length})` : "Effectif complet"}
                  </button>
                  {dirty && <button type="button" className="btn btn-ghost btn-sm" onClick={() => void query.refetch()}><RotateCcw size={14} /> Annuler</button>}
                  <button type="button" className="btn btn-primary btn-sm" disabled={!dirty || save.isPending || cancelled} onClick={() => save.mutate()}>
                    {save.isPending ? <span className="button-spinner" /> : <Save size={14} />} Enregistrer
                  </button>
                </div>
              </div>
              {cancelled && <p className="field-hint">Séance annulée : la saisie des présences est désactivée.</p>}
              {rows.length === 0 ? (
                <EmptyState title="Aucun participant" description="Ajoutez l’effectif de l’équipe pour saisir les présences et les données physiques." />
              ) : (
                <div className="table-scroll">
                  <table className="data-table stats-table">
                    <thead>
                      <tr>
                        <th>Joueur</th>
                        <th>Présence</th>
                        {PHYSICAL.map((c) => <th key={c.key} title={c.title}>{c.label}</th>)}
                        <th title="Charge d’entraînement">sRPE</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((row, index) => {
                        const player = players.get(row.player_id);
                        const saved = session.attendance.find((a) => a.player_id === row.player_id);
                        const name = player ? `${player.first_name} ${player.last_name}` : saved?.player_name ?? "Joueur";
                        const position = player?.primary_position ?? saved?.primary_position;
                        return (
                          <tr key={row.player_id}>
                            <td className="sticky-col">
                              <strong>{player?.jersey_number ?? saved?.jersey_number ?? ""} {name}</strong>
                              <small className="cell-sub">{position ? positionLabels[position] : ""}{player?.availability.status === "unavailable" ? " · indisponible" : ""}</small>
                            </td>
                            <td>
                              <select className="input input-sm" aria-label={`Présence — ${name}`} value={row.status} disabled={cancelled} onChange={(e) => update(index, { status: e.target.value as AttendanceStatus })}>
                                {options(attendanceLabels).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                              </select>
                            </td>
                            {PHYSICAL.map((c) => (
                              <td key={c.key}>
                                <input
                                  className="stat-input"
                                  type="number"
                                  min={c.key === "rpe" ? 1 : 0}
                                  max={c.max}
                                  step={c.step}
                                  aria-label={`${c.title} — ${name}`}
                                  disabled={!present(row.status) || cancelled}
                                  placeholder={c.key === "minutes" && present(row.status) ? String(session.duration_min) : ""}
                                  value={row[c.key] ?? ""}
                                  onChange={(e) => update(index, { [c.key]: e.target.value === "" ? null : Number(e.target.value) } as Partial<AttendanceInput>)}
                                />
                              </td>
                            ))}
                            <td className="number-cell"><strong>{formatNumber(liveLoad(row))}</strong></td>
                            <td>
                              <button type="button" className="icon-button danger" aria-label={`Retirer ${name}`} disabled={cancelled} onClick={() => { setRows((current) => current.filter((_, i) => i !== index)); setDirty(true); }}>
                                <Trash2 size={15} />
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {editing && (
              <TrainingFormModal
                session={session}
                onClose={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  void queryClient.invalidateQueries({ queryKey: ["training", id] });
                  void queryClient.invalidateQueries({ queryKey: ["trainings"] });
                  toast.success("Séance mise à jour.");
                }}
              />
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}
