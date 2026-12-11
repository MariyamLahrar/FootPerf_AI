import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { playerApi, type NotificationItem } from "../../lib/playerApi";
import { relativeTime } from "../../lib/format";
import { NotificationIcon } from "./PlayerUI";

interface Props {
  open: boolean;
  onToggle: () => void;
  onClose: () => void;
}

/** Cloche de l'espace joueur : notifications reelles stockees en base. */
export function PlayerNotificationBell({ open, onToggle, onClose }: Props) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery({
    queryKey: ["player", "notifications", "bell"],
    queryFn: () => playerApi.notifications({ limit: 6 }),
    refetchInterval: 120_000,
  });
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["player", "notifications"] });
  const readOne = useMutation({ mutationFn: playerApi.readNotification, onSuccess: invalidate });
  const readAll = useMutation({ mutationFn: playerApi.readAllNotifications, onSuccess: invalidate });
  const unread = query.data?.unread ?? 0;

  function openItem(item: NotificationItem) {
    if (!item.read_at) readOne.mutate(item.id);
    onClose();
    if (item.link) navigate(item.link);
  }

  return (
    <div className="popover-anchor">
      <button
        className={`icon-button notification-button${open ? " is-open" : ""}`}
        aria-label={unread ? `Notifications (${unread} non lues)` : "Notifications"}
        aria-expanded={open}
        onClick={onToggle}
      >
        <Bell size={19} />
        {unread > 0 && <span className="notification-count">{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && (
        <div className="popover notification-popover player-bell">
          <div className="player-bell-head">
            <div className="popover-heading">Notifications</div>
            {unread > 0 && (
              <button type="button" className="text-button" onClick={() => readAll.mutate()} disabled={readAll.isPending}>
                <CheckCheck size={14} /> Tout marquer lu
              </button>
            )}
          </div>
          {query.isLoading && <p>Chargement…</p>}
          {query.isError && <p>Impossible de charger les notifications.</p>}
          {query.data && query.data.items.length === 0 && <p>Aucune notification.</p>}
          <ul className="player-bell-list">
            {query.data?.items.map((item) => (
              <li key={item.id}>
                <button type="button" className={`player-bell-item${item.read_at ? "" : " is-unread"}`} onClick={() => openItem(item)}>
                  <NotificationIcon kind={item.kind} />
                  <span>
                    <strong>{item.title}</strong>
                    {item.body && <small>{item.body}</small>}
                    <em>{relativeTime(item.created_at)}</em>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <Link className="player-bell-all" to="/player/notifications" onClick={onClose}>
            Voir tout l’historique
          </Link>
        </div>
      )}
    </div>
  );
}
