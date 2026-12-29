import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BellRing, BrainCircuit, Info, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { AiAdminOverviewCard, AiPlayerPanel } from "../../components/ai/AiInsights";
import { SectionCard } from "../../components/player/PlayerUI";
import { Badge } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, SelectInput } from "../../components/ui/Field";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { adminApi } from "../../lib/adminApi";
import { aiApi } from "../../lib/aiApi";

/** Limites affichees sans reformulation : memes valeurs que docs/ai-integration.md et le Coach Assistant. */
const MODULE_LIMITS = [
  { title: "Estimation de performance (ML 1)", text: "Note PlayeRank estimée (échelle propre, ni IPG ni note sur 100). R² 0,023 sur le test ; l'erreur absolue moyenne (0,0117) est une moyenne des erreurs passées, pas un intervalle de confiance. Gardiens non couverts." },
  { title: "Vigilance charge et récupération (ML 2)", text: "Règles de charge (ACWR, monotonie) et de récupération déclarée. Aucun modèle prédictif de blessure validé : aucune probabilité de blessure n'est calculée." },
  { title: "Profil de jeu (ML 3)", text: "Regroupement KMeans par poste (k = 3), silhouettes faibles (0,18 à 0,23). Au moins 10 matchs et 900 minutes requis. La distance au profil n'est pas une probabilité." },
  { title: "Écarts de fatigue (ML 4)", text: "Écart à l'habitude du joueur (seuils expérimentaux p95 = 5,07 et p99 = 6,66 issus de SoccerMon). Un écart n'est ni un diagnostic ni une mesure physiologique de la fatigue." },
];

/** ADMIN : etat des modules IA, agregats anonymes et fiche IA d'un joueur (sans bien-etre ni donnee medicale). */
export function AdminPredictionsPage() {
  const [playerId, setPlayerId] = useState("");
  const players = useQuery({ queryKey: ["admin", "players", "ai-select"], queryFn: () => adminApi.players({ page_size: "200", status: "active" }) });
  const options = (players.data?.items ?? []).map((p) => ({ value: p.id, label: `${p.first_name} ${p.last_name}` }));
  return (
    <div className="module-page">
      <PageHeader eyebrow="Analyse" title="Prédictions IA"
                  description="État des quatre modules IA, agrégats sans nom et fiche IA d'un joueur. Résultats expérimentaux d'aide à l'analyse." />
      <AiAdminOverviewCard />
      <SectionCard title="Fiche IA d'un joueur" icon={<BrainCircuit size={15} />}
                   subtitle="Estimation de performance et profil de jeu ; la vigilance, les écarts de fatigue et le bien-être individuels sont réservés au staff habilité">
        <Field label="Joueur">
          <SelectInput value={playerId} onChange={(e) => setPlayerId(e.target.value)} options={options} placeholder="Choisir un joueur actif" />
        </Field>
        {playerId ? <AiPlayerPanel playerId={playerId} scope="admin" /> : (
          <EmptyState compact title="Aucun joueur sélectionné" description="Le calcul est fait à la demande, pour le joueur choisi uniquement." />
        )}
      </SectionCard>
      <SectionCard title="Limites des modules" icon={<Info size={15} />} subtitle="À lire avant toute interprétation">
        <ul className="ai-limits-list">
          {MODULE_LIMITS.map((m) => <li key={m.title}><strong>{m.title}</strong><span>{m.text}</span></li>)}
        </ul>
      </SectionCard>
    </div>
  );
}

const VIGILANCE: Record<string, string> = { normal: "Normal", vigilance: "Vigilance", attention: "Attention" };
const FATIGUE: Record<string, string> = { habituel: "Habituel", ecart_inhabituel: "Écart inhabituel", ecart_marque: "Écart marqué", ecart_favorable: "Écart favorable" };

/** ADMIN : points d'attention operationnels et comptages anonymes (aucune alerte individuelle de bien-etre). */
export function AdminAlertsPage() {
  const dashboard = useQuery({ queryKey: ["admin", "dashboard", "alerts"], queryFn: () => adminApi.dashboard() });
  const overview = useQuery({ queryKey: ["ai", "admin-overview"], queryFn: aiApi.adminOverview, staleTime: 60_000 });
  return (
    <div className="module-page">
      <PageHeader eyebrow="Analyse" title="Alertes"
                  description="Points d'attention de la plateforme et agrégats anonymes des modules IA. Les alertes individuelles relèvent du staff des équipes concernées." />
      <SectionCard title="Points d'attention opérationnels" icon={<BellRing size={15} />} subtitle="Comptes, affectations, calendrier et disponibilité (motifs médicaux non détaillés)">
        <QueryState isLoading={dashboard.isLoading} error={dashboard.error} onRetry={() => void dashboard.refetch()} label="Chargement des points d'attention">
          {dashboard.data && (dashboard.data.attention.length ? (
            <ul className="dash-list">
              {dashboard.data.attention.map((item, i) => (
                <li key={i}>
                  <span className={`alert-dot ${item.level}`} />
                  <span className="dash-row-copy">
                    <strong>{item.link ? <Link to={item.link}>{item.title}</Link> : item.title}</strong>
                    {item.detail && <small>{item.detail}</small>}
                  </span>
                  <Badge tone={item.level === "attention" ? "amber" : "blue"}>{item.level === "attention" ? "Attention" : "Information"}</Badge>
                </li>
              ))}
            </ul>
          ) : <EmptyState compact title="Rien à signaler" description="Aucun point d'attention détecté sur la plateforme." />)}
        </QueryState>
      </SectionCard>
      <SectionCard title="Modules IA : comptages anonymes" icon={<ShieldCheck size={15} />} subtitle="Nombre de joueurs par niveau, sans nom ni équipe">
        <QueryState isLoading={overview.isLoading} error={overview.error} onRetry={() => void overview.refetch()} label="Calcul des agrégats IA">
          {overview.data && (
            <div className="ai-counts-grid">
              <CountList title="Vigilance charge et récupération" values={overview.data.vigilance_levels} labels={VIGILANCE} />
              <CountList title="Écarts de fatigue" values={overview.data.fatigue_levels} labels={FATIGUE} />
            </div>
          )}
          <p className="ai-disclaimer">Indicateurs expérimentaux sans valeur médicale ; aucune donnée de bien-être individuelle n'est transmise à l'administrateur.</p>
        </QueryState>
      </SectionCard>
    </div>
  );
}

function CountList({ title, values, labels }: { title: string; values: Record<string, number>; labels: Record<string, string> }) {
  const entries = Object.entries(values);
  return (
    <div>
      <h4 className="dash-subtitle">{title}</h4>
      {entries.length ? (
        <ul className="ai-count-list">{entries.map(([k, v]) => <li key={k}><span>{labels[k] ?? k}</span><strong>{v}</strong></li>)}</ul>
      ) : <p className="muted-note">Aucun joueur évalué (questionnaire du jour ou historique insuffisant).</p>}
    </div>
  );
}
