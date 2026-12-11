import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, BrainCircuit, ChevronRight, Info, ListChecks, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { PlayerQuery, SectionCard } from "../../components/player/PlayerUI";
import { Badge } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { PageHeader } from "../../components/ui/PageHeader";
import { playerApi, type Recommendation } from "../../lib/playerApi";

const priorityMeta: Record<Recommendation["priority"], { label: string; tone: "red" | "amber" | "blue"; icon: typeof Info }> = {
  attention: { label: "Attention", tone: "red", icon: AlertTriangle },
  action: { label: "À faire", tone: "amber", icon: ListChecks },
  info: { label: "Information", tone: "blue", icon: Info },
};

export function RecommendationsPage() {
  const query = useQuery({ queryKey: ["player", "recommendations"], queryFn: playerApi.recommendations });
  return (
    <div className="module-page player-page">
      <PageHeader
        eyebrow="ACCOMPAGNEMENT"
        title="Mes recommandations"
        description="Des rappels simples issus de règles documentées à partir de vos propres données. Ils ne constituent ni un avis médical ni un programme d’entraînement."
      />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && (
          <>
            <SectionCard title="Recommandations par règles" icon={<ShieldCheck size={16} />} subtitle={`${query.data.items.length} recommandation(s) active(s)`}>
              {query.data.items.length ? (
                <ul className="reco-list">
                  {query.data.items.map((r) => {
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
            <section className="panel-card ai-placeholder">
              <BrainCircuit size={22} />
              <div>
                <strong>Recommandations par intelligence artificielle</strong>
                <p>{query.data.ai.message}</p>
                <Badge tone="slate">Bloc IA · non disponible</Badge>
              </div>
            </section>
          </>
        )}
      </PlayerQuery>
    </div>
  );
}
