import { useEffect, useRef, useState } from "react";
import { BarChart3, Bot, Send, Sparkles, X } from "lucide-react";
import { Link } from "react-router-dom";
import type { StaffProfile, UserRole } from "../../types";

const SUGGESTIONS: Record<string, string[]> = {
  player: ["Comment ont évolué mes minutes jouées ?", "Quelle est ma charge des 7 derniers jours ?", "Comment progresser sur mes objectifs ?"],
  coach: ["Quels joueurs sont disponibles pour le prochain match ?", "Résume nos 5 derniers résultats", "Quelle composition a été utilisée au dernier match ?"],
  physical_trainer: ["Quels joueurs ont un ACWR élevé ?", "Compare la charge des 2 dernières semaines", "Qui n’a pas répondu au questionnaire de bien-être ?"],
  performance_analyst: ["Classe les joueurs par précision des passes", "Compare deux joueurs sur la saison", "Quelle ligne de jeu produit le plus de xG ?"],
  medical: ["Quels retours sont prévus cette semaine ?", "Quels dossiers n’ont pas été mis à jour récemment ?", "Résume les statuts de l’effectif"],
  admin: ["Combien de comptes sont actifs ?", "Quelles équipes n’ont pas de staff affecté ?", "Résume l’activité de la semaine"],
};

/**
 * Coach Assistant : interface de conversation preparee pour le bloc IA.
 * Le chatbot (Ollama) n'est pas encore developpe : aucun message n'est envoye
 * et aucune reponse n'est simulee.
 */
export function CoachAssistant({ role, profile, onClose }: { role: UserRole; profile?: StaffProfile | null; onClose: () => void }) {
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const suggestions = SUGGESTIONS[role === "staff" ? profile ?? "coach" : role] ?? [];
  const scopeLink = role === "player" ? "/player/assistant" : role === "staff" ? "/staff/assistant" : null;
  const scopeText =
    role === "player"
      ? "Il répondra uniquement à partir de vos propres données (statistiques, charge, bien-être, objectifs)."
      : role === "staff"
        ? "Il répondra uniquement à partir des données autorisées par votre profil et vos équipes affectées."
        : "Il répondra à partir des données d’administration de la plateforme, sans accès aux dossiers médicaux.";

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="coach-panel" role="dialog" aria-label="Coach Assistant">
      <header className="coach-head">
        <span className="coach-avatar"><Bot size={19} /></span>
        <div className="coach-head-copy">
          <strong>Coach Assistant</strong>
          <small><i aria-hidden="true" /> Non connecté — prévu dans le bloc IA</small>
        </div>
        <button type="button" className="icon-button" aria-label="Fermer le Coach Assistant" onClick={onClose}>
          <X size={17} />
        </button>
      </header>

      <div className="coach-messages" aria-live="polite">
        <div className="coach-bubble is-status">
          <strong>État actuel :</strong> le chatbot intelligent n’est pas encore développé. Il sera connecté dans le bloc IA (modèle local Ollama).
          Aucune réponse n’est générée ni simulée pour le moment.
        </div>
        <div className="coach-bubble">
          {scopeText}
          {scopeLink && (
            <>
              {" "}
              <Link to={scopeLink} onClick={onClose}>Voir le périmètre préparé</Link>.
            </>
          )}
        </div>
        <div className="coach-viz-slot">
          <BarChart3 size={20} />
          <span>Emplacement réservé aux visualisations générées par l’assistant (graphiques, tableaux) dans le bloc IA.</span>
        </div>
        <div>
          <p className="dash-note" style={{ marginTop: 0 }}><Sparkles size={12} /> Exemples de questions prévues pour votre rôle :</p>
          <div className="coach-suggestions">
            {suggestions.map((text) => (
              <button
                key={text}
                type="button"
                className="coach-suggestion"
                onClick={() => {
                  setDraft(text);
                  inputRef.current?.focus();
                }}
              >
                {text}
              </button>
            ))}
          </div>
        </div>
      </div>

      <form className="coach-input" onSubmit={(e) => e.preventDefault()}>
        <textarea
          ref={inputRef}
          rows={1}
          value={draft}
          placeholder="Votre question (envoi disponible avec le bloc IA)"
          aria-label="Question pour le Coach Assistant"
          onChange={(e) => setDraft(e.target.value)}
        />
        <button type="submit" disabled aria-label="Envoyer (indisponible tant que le chatbot n’est pas connecté)" title="Envoi indisponible : le chatbot sera connecté dans le bloc IA">
          <Send size={16} />
        </button>
      </form>
      <div className="coach-foot">L’envoi est désactivé : aucune question n’est transmise et aucune réponse n’est simulée.</div>
    </div>
  );
}
