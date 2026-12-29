import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ChevronRight, Info, ListChecks, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { AiInsightsView } from "../../components/ai/AiInsights";
import { PlayerQuery, SectionCard } from "../../components/player/PlayerUI";
import { Badge } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { aiApi } from "../../lib/aiApi";
import { playerApi, type Recommendation } from "../../lib/playerApi";

const priorityMeta: Record<Recommendation["priority"], { label: string; tone: "red" | "amber" | "blue"; icon: typeof Info }> = {
  attention: { label: "Priorité haute", tone: "red", icon: AlertTriangle },
  action: { label: "Action à réaliser", tone: "amber", icon: ListChecks },
  info: { label: "Information", tone: "blue", icon: Info },
};

export function RecommendationsPage() {
  const query = useQuery({ queryKey: ["player", "recommendations"], queryFn: playerApi.recommendations });
  const ai = useQuery({ queryKey: ["ai", "me"], queryFn: aiApi.me, staleTime: 60_000 });
  // rappels deja fusionnes dans une recommandation IA plus complete : non repetes
  const absorbed = new Set(ai.data?.recommendations.absorbed_rules ?? []);
  const rules = query.data?.items.filter((r) => !absorbed.has(r.id)) ?? [];
  return (
    <div className="module-page player-page">
      <PageHeader
        eyebrow="ACCOMPAGNEMENT"
        title="Mes recommandations"
        description="Recommandations personnalisées et rappels issus de règles documentées, calculés à partir de vos propres données. Ils ne constituent ni un avis médical ni un programme d’entraînement."
      />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && (
          <>
            <SectionCard title="Recommandations par règles" icon={<ShieldCheck size={16} />} subtitle={`${rules.length} rappel(s) actif(s)`}>
              {rules.length ? (
                <ul className="reco-list">
                  {rules.map((r) => {
                    const meta = priorityMeta[r.priority];
                    const Icon = meta.icon;
                    return (
                      <li key={r.id} className={`reco-card reco-${r.priority}`}>
                        <span className="reco-icon"><Icon size={18} /></span>
                        <div>
                          <div className="reco-head"><strong>{r.title}</strong><Badge tone={meta.tone}>{meta.label}</Badge></div>
                          <p>{r.message}</p>
                          <small>Règle appliquée : {r.rule}</small>
                        </div>
                        {r.link && <Link to={r.link} className="btn btn-ghost btn-sm">Voir <ChevronRight size={14} /></Link>}
                      </li>
                    );
                  })}
                </ul>
              ) : <EmptyState title="Tout est à jour" description="Aucune recommandation pour le moment." />}
            </SectionCard>
            <QueryState isLoading={ai.isLoading} error={ai.error} onRetry={() => void ai.refetch()} label="Calcul de vos résultats IA">
              {ai.data && <AiInsightsView data={ai.data} audience="player" />}
            </QueryState>
          </>
        )}
      </PlayerQuery>
    </div>
  );
}
