import { useQuery } from "@tanstack/react-query";
import { Bot, Lock, MessageSquareOff, ShieldCheck } from "lucide-react";
import { PlayerQuery, SectionCard } from "../../components/player/PlayerUI";
import { Badge } from "../../components/ui/Badge";
import { PageHeader } from "../../components/ui/PageHeader";
import { playerApi } from "../../lib/playerApi";

const scopeLabels: Record<string, string> = {
  profile: "Mon profil sportif",
  statistics: "Mes statistiques de match",
  matches: "Mes matchs",
  trainings: "Mes entraînements et ma charge",
  wellness: "Mes questionnaires de bien-être",
  recovery: "Ma récupération",
  performance: "Mes 7 dimensions de performance",
  goals: "Mes objectifs",
  recommendations: "Mes recommandations par règles",
};

export function AssistantPage() {
  const query = useQuery({ queryKey: ["player", "assistant"], queryFn: playerApi.assistant });
  return (
    <div className="module-page player-page">
      <PageHeader eyebrow="ACCOMPAGNEMENT" title="Coach Assistant" description="Votre futur assistant conversationnel, limité à vos propres données." />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && (
          <div className="chart-grid">
            <section className="panel-card ai-placeholder ai-placeholder-large">
              <Bot size={30} />
              <div>
                <strong>Le chatbot n’est pas encore activé</strong>
                <p>{query.data.message}</p>
                <Badge tone="slate">Bloc IA · à venir</Badge>
                <div className="assistant-disabled" aria-disabled="true">
                  <MessageSquareOff size={16} />
                  <span>La saisie de questions sera disponible lors de l’intégration du bloc IA.</span>
                </div>
              </div>
            </section>
            <SectionCard title="Périmètre de données préparé" icon={<ShieldCheck size={16} />} subtitle="L’assistant ne pourra lire que vos données, jamais celles des autres joueurs.">
              <ul className="scope-list">
                {query.data.scopes.map((s) => <li key={s}><Lock size={13} /> {scopeLabels[s] ?? s}</li>)}
              </ul>
            </SectionCard>
          </div>
        )}
      </PlayerQuery>
    </div>
  );
}
