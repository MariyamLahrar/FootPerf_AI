import { useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BedDouble, CalendarCheck, CheckCircle2, Flame, HeartPulse, Moon, Pencil, Smile } from "lucide-react";
import { cartesian, shortDay } from "../../components/player/charts";
import { MonthCalendar, PlayerQuery, RulesNote, ScaleSelector, SectionCard, show, type CalendarMark } from "../../components/player/PlayerUI";
import { Badge } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, FormError, TextArea } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { PageHeader } from "../../components/ui/PageHeader";
import { Tabs } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { apiErrorMessage } from "../../lib/api";
import { formatWeekday } from "../../lib/format";
import { playerApi, wellnessFlagLabels, zoneLabels, zoneTones, type WellnessOverview, type WellnessValues } from "../../lib/playerApi";

const SCALES: { key: keyof Omit<WellnessValues, "sleep_hours" | "comment">; label: string; low: string; high: string; invert?: boolean }[] = [
  { key: "sleep_quality", label: "Qualité du sommeil", low: "Très mauvaise", high: "Excellente" },
  { key: "fatigue", label: "Fatigue", low: "Aucune", high: "Épuisé", invert: true },
  { key: "stress", label: "Stress", low: "Très détendu", high: "Très stressé", invert: true },
  { key: "mood", label: "Humeur", low: "Très mauvaise", high: "Excellente" },
  { key: "soreness", label: "Douleurs musculaires", low: "Aucune", high: "Très fortes", invert: true },
  { key: "motivation", label: "Motivation", low: "Très faible", high: "Très élevée" },
];

const DEFAULT: WellnessValues = { sleep_hours: 8, sleep_quality: 3, fatigue: 3, stress: 3, mood: 3, soreness: 3, motivation: 3, comment: null };

export function WellnessPage() {
  const [days, setDays] = useState<"30" | "90">("30");
  const query = useQuery({ queryKey: ["player", "wellness", days], queryFn: () => playerApi.wellness(Number(days)) });
  return (
    <div className="module-page player-page">
      <PageHeader
        eyebrow="SANTÉ ET BIEN-ÊTRE"
        title="Mon bien-être"
        description="Votre questionnaire quotidien : une réponse par jour, modifiable jusqu’à minuit. Vos réponses ne sont visibles que par vous et le staff habilité."
        actions={<Tabs<"30" | "90"> value={days} onChange={setDays} tabs={[{ value: "30", label: "30 jours" }, { value: "90", label: "90 jours" }]} />}
      />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && <WellnessContent data={query.data} />}
      </PlayerQuery>
    </div>
  );
}

function WellnessContent({ data }: { data: WellnessOverview }) {
  const today = data.today_entry;
  const [editing, setEditing] = useState(!today);
  const a7 = data.averages_7d;
  const entries = data.entries;

  const marks = useMemo(() => {
    const result: Record<string, CalendarMark[]> = {};
    for (const e of entries) result[e.entry_date] = [{ tone: zoneTones[e.zone], label: `Score ${e.score}/25 · ${zoneLabels[e.zone]}` }];
    return result;
  }, [entries]);

  return (
    <>
      <div className="wellness-layout">
        <SectionCard
          title={today ? "Questionnaire du jour" : "Comment vous sentez-vous aujourd’hui ?"}
          icon={<HeartPulse size={16} />}
          subtitle={formatWeekday(data.today)}
          className="wellness-form-card"
          actions={today && !editing ? <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditing(true)}><Pencil size={14} /> Modifier</button> : undefined}
        >
          {today && !editing ? (
            <div className="wellness-done">
              <span className="wellness-done-icon"><CheckCircle2 size={28} /></span>
              <div>
                <strong>Questionnaire complété</strong>
                <p>Score du jour : <b>{today.score}/25</b> <Badge tone={zoneTones[today.zone]}>{zoneLabels[today.zone]}</Badge></p>
                {today.flags.length > 0 && <p className="flag-list">{today.flags.map((f) => <Badge key={f} tone="amber">{wellnessFlagLabels[f] ?? f}</Badge>)}</p>}
              </div>
            </div>
          ) : (
            <WellnessForm initial={today ?? DEFAULT} isUpdate={Boolean(today)} onDone={() => setEditing(false)} onCancel={today ? () => setEditing(false) : undefined} />
          )}
        </SectionCard>
        <div className="wellness-side">
          <div className="kpi-grid kpi-grid-2">
            <KpiCard label="Score moyen (7 j)" value={show(a7.score, "/25")} icon={Smile} tone="green" footnote={`Période : ${show(data.averages_period.score, "/25")}`} />
            <KpiCard label="Sommeil moyen (7 j)" value={show(a7.sleep_hours, " h")} icon={Moon} tone="blue" footnote={`Qualité ${show(a7.sleep_quality, "/5")}`} />
            <KpiCard label="Fatigue moyenne (7 j)" value={show(a7.fatigue, "/5")} icon={Flame} tone="amber" footnote={`Douleurs ${show(a7.soreness, "/5")} · stress ${show(a7.stress, "/5")}`} />
            <KpiCard label="Régularité" value={`${data.completed_days}/${data.period_days} j`} icon={CalendarCheck} tone="violet" footnote={`Série en cours : ${data.streak} jour(s)`} />
          </div>
          <SectionCard title="Calendrier des réponses" icon={<CalendarCheck size={16} />}>
            <MonthCalendar marks={marks} />
            <p className="muted-note"><i className="legend-dot dot-green" /> Bon (≥ 20) <i className="legend-dot dot-amber" /> À surveiller (15-19) <i className="legend-dot dot-red" /> Bas (&lt; 15)</p>
          </SectionCard>
        </div>
      </div>

      {entries.length ? (
        <>
          <div className="chart-grid">
            <SectionCard title="Score de bien-être" icon={<Smile size={16} />} subtitle="De 5 à 25 · zones bon / à surveiller / bas" className="chart-card">
              <Chart height={250} option={cartesian(entries.map((e) => shortDay(e.entry_date)), [{ name: "Score", data: entries.map((e) => e.score), area: true }], { yMin: 5, yMax: 25 })} />
            </SectionCard>
            <SectionCard title="Sommeil" icon={<BedDouble size={16} />} subtitle="Durée (h) et qualité (1-5)" className="chart-card">
              <Chart height={250} option={cartesian(entries.map((e) => shortDay(e.entry_date)), [
                { name: "Heures", data: entries.map((e) => e.sleep_hours), type: "bar", color: "#3B82F6" },
                { name: "Qualité", data: entries.map((e) => e.sleep_quality), yAxisIndex: 1, color: "#0F172A" },
              ], { secondAxis: true })} />
            </SectionCard>
          </div>
          <SectionCard title="Fatigue, stress et douleurs" icon={<Flame size={16} />} subtitle="Échelles de 1 (faible) à 5 (élevé)" className="chart-card">
            <Chart height={240} option={cartesian(entries.map((e) => shortDay(e.entry_date)), [
              { name: "Fatigue", data: entries.map((e) => e.fatigue), color: "#F59E0B" },
              { name: "Stress", data: entries.map((e) => e.stress), color: "#8B5CF6" },
              { name: "Douleurs", data: entries.map((e) => e.soreness), color: "#EF4444" },
              { name: "Motivation", data: entries.map((e) => e.motivation), color: "#10B981" },
            ], { yMin: 1, yMax: 5 })} />
          </SectionCard>
          <SectionCard title="Historique" icon={<CalendarCheck size={16} />} className="table-card">
            <div className="table-scroll">
              <table className="data-table compact-table">
                <thead><tr><th>Date</th><th className="number-cell">Score</th><th>Zone</th><th className="number-cell">Sommeil</th><th className="number-cell">Qualité</th><th className="number-cell">Fatigue</th><th className="number-cell">Stress</th><th className="number-cell">Humeur</th><th className="number-cell">Douleurs</th><th className="number-cell">Motivation</th><th>Écart perso (z)</th><th>Commentaire</th></tr></thead>
                <tbody>
                  {[...entries].reverse().map((e) => (
                    <tr key={e.id}>
                      <td>{formatWeekday(e.entry_date)}</td>
                      <td className="number-cell"><strong>{e.score}</strong></td>
                      <td><Badge tone={zoneTones[e.zone]}>{zoneLabels[e.zone]}</Badge></td>
                      <td className="number-cell">{show(e.sleep_hours, " h", 2)}</td>
                      <td className="number-cell">{e.sleep_quality}</td>
                      <td className="number-cell">{e.fatigue}</td>
                      <td className="number-cell">{e.stress}</td>
                      <td className="number-cell">{e.mood}</td>
                      <td className="number-cell">{e.soreness}</td>
                      <td className="number-cell">{e.motivation}</td>
                      <td>{e.z_score === null ? <small className="muted-note">historique insuffisant</small> : <span className={e.z_score <= -1 ? "text-bad" : undefined}>{show(e.z_score, "", 2)}</span>}</td>
                      <td className="muted-cell">{e.comment ?? ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>
        </>
      ) : (
        <section className="panel-card"><EmptyState title="Aucune réponse" description="Votre historique apparaîtra après votre premier questionnaire." /></section>
      )}
      <RulesNote rules={data.rules} />
    </>
  );
}

function WellnessForm({ initial, isUpdate, onDone, onCancel }: { initial: WellnessValues; isUpdate: boolean; onDone: () => void; onCancel?: () => void }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  // Seuls les champs du questionnaire sont envoyes (l'API refuse tout champ supplementaire).
  const [values, setValues] = useState<WellnessValues>({
    sleep_hours: initial.sleep_hours,
    sleep_quality: initial.sleep_quality,
    fatigue: initial.fatigue,
    stress: initial.stress,
    mood: initial.mood,
    soreness: initial.soreness,
    motivation: initial.motivation,
    comment: initial.comment ?? "",
  });
  const mutation = useMutation({
    mutationFn: () => playerApi.saveWellness({ ...values, comment: values.comment?.trim() || null }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["player"] });
      toast.success(isUpdate ? "Questionnaire du jour modifié." : "Questionnaire enregistré. Merci !");
      onDone();
    },
  });
  const preview = values.sleep_quality + values.mood + (6 - values.fatigue) + (6 - values.stress) + (6 - values.soreness);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (values.sleep_hours < 0 || values.sleep_hours > 14) return;
    mutation.mutate();
  }

  return (
    <form className="wellness-form" onSubmit={submit}>
      <div className="wellness-question">
        <div className="wellness-question-head">
          <span>Durée de sommeil</span>
          <strong>{values.sleep_hours.toLocaleString("fr-FR")} h</strong>
        </div>
        <input
          type="range"
          className="range-input"
          min={0}
          max={14}
          step={0.25}
          value={values.sleep_hours}
          aria-label="Durée de sommeil en heures"
          onChange={(e) => setValues({ ...values, sleep_hours: Number(e.target.value) })}
        />
        <div className="scale-legend"><span>0 h</span><span>14 h</span></div>
      </div>
      {SCALES.map((scale) => (
        <div key={scale.key} className="wellness-question">
          <div className="wellness-question-head"><span>{scale.label}</span><strong>{values[scale.key]}/5</strong></div>
          <ScaleSelector name={scale.label} value={values[scale.key]} low={scale.low} high={scale.high} invert={scale.invert} onChange={(n) => setValues({ ...values, [scale.key]: n })} />
        </div>
      ))}
      <Field label="Commentaire (facultatif)" hint="500 caractères maximum. Pour un problème de santé, adressez-vous directement au staff médical.">
        <TextArea maxLength={500} value={values.comment ?? ""} onChange={(e) => setValues({ ...values, comment: e.target.value })} />
      </Field>
      <div className="wellness-preview">Score estimé : <strong>{preview}/25</strong></div>
      <FormError message={mutation.isError ? apiErrorMessage(mutation.error) : null} />
      <div className="form-actions">
        {onCancel && <button type="button" className="btn btn-ghost" onClick={onCancel}>Annuler</button>}
        <button type="submit" className="btn btn-primary" disabled={mutation.isPending}>
          {mutation.isPending && <span className="button-spinner" />} {isUpdate ? "Mettre à jour mon questionnaire" : "Enregistrer mon questionnaire"}
        </button>
      </div>
    </form>
  );
}
