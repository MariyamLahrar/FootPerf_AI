import { useQuery } from "@tanstack/react-query";
import { Lock, ShieldCheck } from "lucide-react";
import { CoachChat } from "../../components/assistant/CoachChat";
import { SectionCard } from "../../components/player/PlayerUI";
import { PageHeader } from "../../components/ui/PageHeader";
import { playerApi } from "../../lib/playerApi";

const scopeLabels: Record<string, string> = {
  profile: "Mon profil sportif",
  statistics: "Mes statistiques de match",
  matches: "Mes matchs",
  trainings: "Mes entraînements et ma charge",
  wellness: "Mes questionnaires de bien-être",
  recovery: "Ma récupération",
  performance: "Mes 7 dimensions de performance et mon IPG",
  goals: "Mes objectifs",
  recommendations: "Mes recommandations",
};

export function AssistantPage() {
  const query = useQuery({ queryKey: ["player", "assistant"], queryFn: playerApi.assistant });
  return (
    <div className="module-page player-page">
      <PageHeader eyebrow="ACCOMPAGNEMENT" title="Coach Assistant" description="Assistant local (Ollama, qwen2.5:3b), limité à vos propres données." />
      <div className="assistant-page-grid">
        <CoachChat variant="page" />
        <SectionCard title="Périmètre de l’assistant" icon={<ShieldCheck size={16} />} subtitle="Il ne lit que vos données, jamais celles des autres joueurs.">
          {query.data ? (
            <ul className="scope-list">
              {query.data.scopes.map((s) => <li key={s}><Lock size={13} /> {scopeLabels[s] ?? s}</li>)}
            </ul>
          ) : (
            <p className="dash-note">Chargement du périmètre…</p>
          )}
          <p className="dash-note">
            Les tableaux et graphiques sont calculés par FootPerf, pas par le modèle. Les résultats IA sont expérimentaux ; aucune réponse ne constitue
            un avis médical.
          </p>
        </SectionCard>
      </div>
    </div>
  );
}
