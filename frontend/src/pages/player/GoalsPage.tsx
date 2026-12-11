import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArchiveRestore, CheckCircle2, Clock, Pencil, Plus, Target } from "lucide-react";
import { PlayerQuery, ProgressBar } from "../../components/player/PlayerUI";
import { Badge, DemoBadge } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, FormGrid, SelectInput, TextInput, toNumber } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { Tabs } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { formatDate, options, todayIso } from "../../lib/format";
import { goalCategoryLabels, goalMetricLabels, goalStatusLabels, playerApi, type Goal, type GoalCategory, type GoalMetric, type GoalStatus } from "../../lib/playerApi";

/** Indicateur suggere par categorie (le joueur peut en choisir un autre). */
const METRICS_BY_CATEGORY: Record<GoalCategory, GoalMetric[]> = {
  technical: ["pass_accuracy", "goals", "assists", "minutes", "manual"],
  physical: ["minutes", "manual"],
  attendance: ["training_attendance", "manual"],
  wellness: ["sleep_hours", "wellness_score", "wellness_streak", "manual"],
  other: ["goals", "assists", "minutes", "pass_accuracy", "training_attendance", "sleep_hours", "wellness_score", "wellness_streak", "manual"],
};

export function GoalsPage() {
  const query = useQuery({ queryKey: ["player", "goals"], queryFn: playerApi.goals });
  const [tab, setTab] = useState<GoalStatus>("active");
  const [editing, setEditing] = useState<Goal | "new" | null>(null);
  const [archiving, setArchiving] = useState<Goal | null>(null);
  const toast = useToast();
  const queryClient = useQueryClient();
  const archive = useMutation({
    mutationFn: (goal: Goal) => playerApi.updateGoal(goal.id, { status: goal.status === "archived" ? "active" : "archived" }),
    onSuccess: (goal) => {
      void queryClient.invalidateQueries({ queryKey: ["player"] });
      toast.success(goal.status === "archived" ? "Objectif archivé." : "Objectif réactivé.");
      setArchiving(null);
    },
    onError: (error) => {
      toast.error(apiErrorMessage(error));
      setArchiving(null);
    },
  });
  const goals = query.data ?? [];
  const visible = goals.filter((g) => g.status === tab);

  return (
    <div className="module-page player-page">
      <PageHeader
        eyebrow="ACCOMPAGNEMENT"
        title="Mes objectifs"
        description="Fixez-vous des objectifs personnels : la progression est calculée automatiquement à partir de vos données, sans modifier vos statistiques officielles."
        actions={<button type="button" className="btn btn-primary" onClick={() => setEditing("new")}><Plus size={16} /> Nouvel objectif</button>}
      />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        <section className="panel-card table-card">
          <div className="filter-bar">
            <Tabs<GoalStatus>
              value={tab}
              onChange={setTab}
              tabs={(["active", "achieved", "archived"] as GoalStatus[]).map((s) => ({ value: s, label: goalStatusLabels[s], count: goals.filter((g) => g.status === s).length }))}
            />
          </div>
          {visible.length === 0 ? (
            <EmptyState title="Aucun objectif" description={tab === "active" ? "Créez votre premier objectif pour suivre votre progression." : "Aucun objectif dans cette catégorie."} />
          ) : (
            <div className="goal-grid">
              {visible.map((goal) => (
                <article key={goal.id} className={`goal-card status-${goal.status}`}>
                  <header>
                    <Badge tone="navy">{goalCategoryLabels[goal.category]}</Badge>
                    {goal.is_demo && <DemoBadge />}
                    <div className="row-actions">
                      {goal.status !== "achieved" && goal.status !== "archived" && (
                        <button type="button" className="icon-button" aria-label={`Modifier ${goal.title}`} title="Modifier" onClick={() => setEditing(goal)}><Pencil size={15} /></button>
                      )}
                      <button type="button" className="icon-button" aria-label={goal.status === "archived" ? `Réactiver ${goal.title}` : `Archiver ${goal.title}`} title={goal.status === "archived" ? "Réactiver" : "Archiver"} onClick={() => setArchiving(goal)}>
                        {goal.status === "archived" ? <ArchiveRestore size={15} /> : <Archive size={15} />}
                      </button>
                    </div>
                  </header>
                  <h3>{goal.title}</h3>
                  <p className="goal-metric">{goalMetricLabels[goal.metric]}</p>
                  <div className="goal-progress">
                    <strong>{goal.current_value === null ? "—" : goal.current_value.toLocaleString("fr-FR")}</strong>
                    <span>/ {goal.target_value.toLocaleString("fr-FR")} {goal.unit}</span>
                    <em>{goal.progress === null ? "—" : `${Math.round(goal.progress)} %`}</em>
                  </div>
                  <ProgressBar value={goal.progress} tone={goal.status === "achieved" ? "green" : (goal.progress ?? 0) >= 50 ? "blue" : "amber"} label={goal.title} />
                  <footer>
                    {goal.status === "achieved" ? (
                      <span className="goal-done"><CheckCircle2 size={14} /> Atteint {goal.achieved_at ? `le ${formatDate(goal.achieved_at)}` : ""}</span>
                    ) : (
                      <span><Clock size={13} /> {goal.days_left >= 0 ? `${goal.days_left} jour(s) restant(s)` : "Échéance dépassée"} · {formatDate(goal.deadline)}</span>
                    )}
                    {goal.current_value === null && <small>Aucune donnée encore disponible pour cet indicateur.</small>}
                  </footer>
                </article>
              ))}
            </div>
          )}
        </section>
      </PlayerQuery>
      {editing && <GoalModal goal={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
      <ConfirmDialog
        open={archiving !== null}
        title={archiving?.status === "archived" ? "Réactiver cet objectif ?" : "Archiver cet objectif ?"}
        message={archiving?.status === "archived" ? "L’objectif redeviendra actif." : "L’objectif sera conservé dans l’onglet « Archivé »."}
        confirmLabel={archiving?.status === "archived" ? "Réactiver" : "Archiver"}
        pending={archive.isPending}
        onClose={() => setArchiving(null)}
        onConfirm={() => archiving && archive.mutate(archiving)}
      />
    </div>
  );
}

function GoalModal({ goal, onClose }: { goal: Goal | null; onClose: () => void }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const inMonth = new Date(Date.now() + 30 * 86_400_000).toISOString().slice(0, 10);
  const [form, setForm] = useState({
    title: goal?.title ?? "",
    category: (goal?.category ?? "technical") as GoalCategory,
    metric: (goal?.metric ?? "pass_accuracy") as GoalMetric,
    target_value: goal ? String(goal.target_value) : "",
    start_date: goal?.start_date ?? todayIso(),
    deadline: goal?.deadline ?? inMonth,
    manual_value: goal?.manual_value !== null && goal?.manual_value !== undefined ? String(goal.manual_value) : "",
  });
  const [localError, setLocalError] = useState<string | null>(null);
  const mutation = useMutation({
    mutationFn: () => {
      const target = toNumber(form.target_value);
      const manual = form.metric === "manual" ? toNumber(form.manual_value) : null;
      if (goal) {
        return playerApi.updateGoal(goal.id, {
          title: form.title.trim(),
          target_value: target,
          deadline: form.deadline,
          ...(goal.metric === "manual" ? { manual_value: manual } : {}),
        });
      }
      return playerApi.createGoal({
        title: form.title.trim(),
        category: form.category,
        metric: form.metric,
        target_value: target,
        start_date: form.start_date,
        deadline: form.deadline,
        ...(form.metric === "manual" && manual !== null ? { manual_value: manual } : {}),
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["player"] });
      toast.success(goal ? "Objectif mis à jour." : "Objectif créé.");
      onClose();
    },
  });
  const errors = apiFieldErrors(mutation.error);
  const metricChoices = METRICS_BY_CATEGORY[form.category].map((m) => ({ value: m, label: goalMetricLabels[m] }));

  function submit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    const target = toNumber(form.target_value);
    if (form.title.trim().length < 3) return setLocalError("Le titre doit contenir au moins 3 caractères.");
    if (target === null || target <= 0) return setLocalError("La cible doit être un nombre positif.");
    if (["pass_accuracy", "training_attendance"].includes(form.metric) && target > 100) return setLocalError("Un objectif en pourcentage ne peut pas dépasser 100.");
    if (form.deadline < form.start_date) return setLocalError("La date limite doit être postérieure à la date de début.");
    mutation.mutate();
  }

  return (
    <Modal
      open
      title={goal ? "Modifier l’objectif" : "Nouvel objectif"}
      description="La progression se met à jour automatiquement à partir de vos données."
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button type="submit" form="goal-form" className="btn btn-primary" disabled={mutation.isPending}>{mutation.isPending && <span className="button-spinner" />} {goal ? "Enregistrer" : "Créer l’objectif"}</button>
        </>
      }
    >
      <form id="goal-form" className="stack-form" onSubmit={submit}>
        <FormGrid>
          <Field label="Titre" required wide error={errors.title}><TextInput maxLength={120} value={form.title} placeholder="Ex. : atteindre 85 % de passes réussies" onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
          {!goal && (
            <>
              <Field label="Catégorie" required>
                <SelectInput value={form.category} options={options(goalCategoryLabels)} onChange={(e) => {
                  const category = e.target.value as GoalCategory;
                  setForm({ ...form, category, metric: METRICS_BY_CATEGORY[category][0] });
                }} />
              </Field>
              <Field label="Indicateur suivi" required error={errors.metric}>
                <SelectInput value={form.metric} options={metricChoices} onChange={(e) => setForm({ ...form, metric: e.target.value as GoalMetric })} />
              </Field>
            </>
          )}
          <Field label="Valeur cible" required error={errors.target_value}><TextInput inputMode="decimal" value={form.target_value} onChange={(e) => setForm({ ...form, target_value: e.target.value })} /></Field>
          {(goal ? goal.metric === "manual" : form.metric === "manual") && (
            <Field label="Progression actuelle" hint="Suivi manuel uniquement" error={errors.manual_value}><TextInput inputMode="decimal" value={form.manual_value} onChange={(e) => setForm({ ...form, manual_value: e.target.value })} /></Field>
          )}
          {!goal && <Field label="Date de début" required><TextInput type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></Field>}
          <Field label="Date limite" required error={errors.deadline}><TextInput type="date" min={form.start_date} value={form.deadline} onChange={(e) => setForm({ ...form, deadline: e.target.value })} /></Field>
        </FormGrid>
        <FormError message={localError ?? (mutation.isError && !Object.keys(errors).length ? apiErrorMessage(mutation.error) : null)} />
        <p className="muted-note"><Target size={13} /> Les statistiques officielles ne sont jamais modifiées par un objectif.</p>
      </form>
    </Modal>
  );
}
