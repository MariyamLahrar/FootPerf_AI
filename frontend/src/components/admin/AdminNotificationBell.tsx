import { useQuery } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { Link } from "react-router-dom";
import { adminApi } from "../../lib/adminApi";

interface Props {
  open: boolean;
  onToggle: () => void;
  onClose: () => void;
}

/**
 * Cloche ADMIN : points d'attention calcules a partir des donnees de la plateforme (tableau de bord ADMIN).
 * Ils ne sont pas stockes : aucun etat « lu », ils disparaissent quand la situation est corrigee.
 * Aucun nom ni detail medical ou de bien-etre.
 */
export function AdminNotificationBell({ open, onToggle, onClose }: Props) {
  const query = useQuery({ queryKey: ["admin", "dashboard", "alerts"], queryFn: () => adminApi.dashboard(), refetchInterval: 300_000 });
  const items = query.data?.attention ?? [];
  const important = items.filter((i) => i.level === "attention").length;
  return (
    <div className="popover-anchor">
      <button
        className={`icon-button notification-button${open ? " is-open" : ""}`}
        aria-label={important ? `Notifications (${important} point(s) d'attention)` : "Notifications"}
        aria-expanded={open}
        onClick={onToggle}
      >
        <Bell size={19} />
        {important > 0 && <span className="notification-count">{important > 9 ? "9+" : important}</span>}
      </button>
      {open && (
        <div className="popover notification-popover player-bell">
          <div className="player-bell-head">
            <div className="popover-heading">Points d'attention</div>
          </div>
          {query.isLoading && <p>Chargement…</p>}
          {query.isError && <p>Impossible de charger les points d'attention.</p>}
          {query.data && items.length === 0 && <p>Aucun point d'attention.</p>}
          <ul className="player-bell-list">
            {items.slice(0, 6).map((item, i) => (
              <li key={i}>
                {item.link ? (
                  <Link className="player-bell-item" to={item.link} onClick={onClose}>
                    <span className={`alert-dot ${item.level}`} />
                    <span><strong>{item.title}</strong>{item.detail && <small>{item.detail}</small>}</span>
                  </Link>
                ) : (
                  <span className="player-bell-item"><span className={`alert-dot ${item.level}`} /><span><strong>{item.title}</strong></span></span>
                )}
              </li>
            ))}
          </ul>
          <Link className="text-button" to="/admin/alertes" onClick={onClose}>Voir toutes les alertes</Link>
        </div>
      )}
    </div>
  );
}
