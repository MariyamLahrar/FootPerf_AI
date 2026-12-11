import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CheckCheck, ChevronRight } from "lucide-react";
import { Link } from "react-router-dom";
import { NotificationIcon, PlayerQuery } from "../../components/player/PlayerUI";
import { EmptyState } from "../../components/ui/EmptyState";
import { PageHeader } from "../../components/ui/PageHeader";
import { Tabs } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { apiErrorMessage } from "../../lib/api";
import { formatDateTime, relativeTime } from "../../lib/format";
import { playerApi } from "../../lib/playerApi";

const kindLabels: Record<string, string> = { match: "Match", training: "Entraînement", wellness: "Bien-être", goal: "Objectif", stats: "Statistiques" };

export function NotificationsPage() {
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const toast = useToast();
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: ["player", "notifications", filter],
    queryFn: () => playerApi.notifications({ unread_only: filter === "unread", limit: 100 }),
  });
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["player", "notifications"] });
  const readOne = useMutation({ mutationFn: playerApi.readNotification, onSuccess: invalidate, onError: (e) => toast.error(apiErrorMessage(e)) });
  const readAll = useMutation({
    mutationFn: playerApi.readAllNotifications,
    onSuccess: (data) => {
      void invalidate();
      toast.success(`${data.updated} notification(s) marquée(s) comme lue(s).`);
    },
  });
  const unread = query.data?.unread ?? 0;

  return (
    <div className="module-page player-page">
      <PageHeader
        eyebrow="ACCOMPAGNEMENT"
        title="Mes notifications"
        description="Prochains matchs et entraînements, questionnaire du jour, objectifs atteints et nouvelles statistiques."
        actions={<button type="button" className="btn btn-ghost" disabled={!unread || readAll.isPending} onClick={() => readAll.mutate()}><CheckCheck size={16} /> Tout marquer comme lu</button>}
      />
      <section className="panel-card table-card">
        <div className="filter-bar">
          <Tabs<"all" | "unread"> value={filter} onChange={setFilter} tabs={[{ value: "all", label: "Toutes", count: query.data && filter === "all" ? query.data.total : undefined }, { value: "unread", label: "Non lues", count: unread }]} />
        </div>
        <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
          {query.data && query.data.items.length === 0 && <EmptyState title="Aucune notification" description={filter === "unread" ? "Vous avez tout lu." : "Votre historique est vide."} />}
          <ul className="notification-list">
            {query.data?.items.map((n) => (
              <li key={n.id} className={n.read_at ? "" : "is-unread"}>
                <NotificationIcon kind={n.kind} />
                <div>
                  <strong>{n.title}</strong>
                  {n.body && <p>{n.body}</p>}
                  <small title={formatDateTime(n.created_at)}>{kindLabels[n.kind] ?? "Info"} · {relativeTime(n.created_at)}{n.read_at ? " · lue" : ""}</small>
                </div>
                <div className="row-actions">
                  {!n.read_at && (
                    <button type="button" className="icon-button" title="Marquer comme lue" aria-label={`Marquer « ${n.title} » comme lue`} onClick={() => readOne.mutate(n.id)}><Check size={16} /></button>
                  )}
                  {n.link && (
                    <Link className="icon-button" to={n.link} title="Ouvrir" aria-label={`Ouvrir « ${n.title} »`} onClick={() => !n.read_at && readOne.mutate(n.id)}><ChevronRight size={16} /></Link>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </PlayerQuery>
      </section>
    </div>
  );
}
