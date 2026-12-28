import { useEffect } from "react";
import { Maximize2 } from "lucide-react";
import { Link } from "react-router-dom";
import { CoachChat } from "../assistant/CoachChat";
import type { StaffProfile, UserRole } from "../../types";

/**
 * Coach Assistant (bouton flottant) : conversation locale avec Ollama (qwen2.5:3b).
 * Le perimetre (role, profil STAFF, equipes affectees) est determine par le backend a partir du jeton ;
 * la conversation est partagee avec la page « Coach Assistant » (plein ecran).
 */
export function CoachAssistant({ role, onClose }: { role: UserRole; profile?: StaffProfile | null; onClose: () => void }) {
  const fullPage = role === "player" ? "/player/assistant" : role === "staff" ? "/staff/assistant" : null;

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="coach-panel has-chat" role="dialog" aria-label="Coach Assistant">
      <CoachChat
        variant="panel"
        onClose={onClose}
        headerExtra={fullPage ? (
          <Link to={fullPage} className="chat-head-link" onClick={onClose} title="Ouvrir en plein écran (la conversation est conservée)">
            <Maximize2 size={12} /> Plein écran
          </Link>
        ) : undefined}
      />
    </div>
  );
}
