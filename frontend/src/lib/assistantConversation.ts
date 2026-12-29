// Conversation du Coach Assistant : une seule conversation en memoire (panneau et page), liee a l'identite
// authentifiee (id renvoye par /auth/me, verifie par le serveur). Rien n'est stocke dans le navigateur.
//
// Isolation entre comptes :
// - bindConversationOwner(id) est appele par AuthProvider a chaque identite verifiee ; un autre id efface tout ;
// - resetConversation() est appele a la connexion, a la deconnexion, sur 401 et sur notification d'un autre onglet ;
// - chaque reponse porte le numero de generation de la conversation : une reponse tardive d'une conversation
//   effacee (ancien compte, nouvelle conversation) est ignoree, et sa requete est annulee.
import { useSyncExternalStore } from "react";
import { AssistantError, streamChat, type AnswerMode, type AssistantResult } from "./assistantApi";

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  text: string;
  results?: AssistantResult[];
  mode?: AnswerMode;
  notices?: string[];
  pending?: boolean;
  phase?: "prepare" | "write";
  error?: string;
  question?: string;
  timings?: { prepare_ms: number; first_token_ms?: number | null; total_ms: number };
  startedAt?: number;
}

export const MAX_MESSAGES = 30; // historique affiche (limite)
export const MAX_HISTORY = 4; // echanges precedents envoyes (reprise du joueur, du sujet ou de la periode)
const CLIENT_TIMEOUT_MS = 180_000;

let messages: ChatMessage[] = [];
let controller: AbortController | null = null;
let owner: string | null = null;
let generation = 0;
let nextId = 1;
const listeners = new Set<() => void>();

function emit() {
  listeners.forEach((listener) => listener());
}

function setMessages(update: (current: ChatMessage[]) => ChatMessage[]) {
  messages = update(messages).slice(-MAX_MESSAGES);
  emit();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useConversation() {
  return useSyncExternalStore(subscribe, () => messages);
}

/** Efface la conversation, annule la requete en cours et invalide toute reponse tardive. */
export function resetConversation() {
  generation += 1;
  controller?.abort("reset");
  controller = null;
  messages = [];
  emit();
}

/** Lie la conversation a l'utilisateur authentifie ; tout changement d'identite (ou deconnexion) l'efface. */
export function bindConversationOwner(userId: string | null) {
  if (userId === owner) return;
  owner = userId;
  resetConversation();
}

export function conversationOwner() {
  return owner;
}

export function stopGeneration() {
  controller?.abort();
}

export async function ask(question: string, useLlm: boolean) {
  if (!owner) return;
  const gen = generation;
  // contexte de suivi : questions precedentes et sujet resolu par le serveur (jamais de reponse redigee)
  const history = messages
    .filter((m) => m.role === "user")
    .map((m) => m.text)
    .slice(-MAX_HISTORY);
  const userId = nextId++;
  const id = nextId++;
  setMessages((list) => [
    ...list,
    { id: userId, role: "user", text: question },
    { id, role: "assistant", text: "", pending: true, phase: "prepare", question, startedAt: Date.now(), notices: [] },
  ]);
  const patch = (changes: Partial<ChatMessage> | ((m: ChatMessage) => Partial<ChatMessage>)) => {
    if (gen !== generation) return; // conversation effacee entre-temps : reponse ignoree
    setMessages((list) => list.map((m) => (m.id === id ? { ...m, ...(typeof changes === "function" ? changes(m) : changes) } : m)));
  };
  controller?.abort();
  const current = new AbortController();
  controller = current;
  const timer = window.setTimeout(() => current.abort("timeout"), CLIENT_TIMEOUT_MS);
  try {
    await streamChat(question, history, useLlm, (event) => {
      if (event.type === "meta") patch({ results: event.results, mode: event.mode, phase: "write" });
      else if (event.type === "token") patch((m) => ({ text: m.text + event.text }));
      else if (event.type === "notice") patch((m) => ({ notices: [...(m.notices ?? []), event.message] }));
      else if (event.type === "done") patch({ text: event.answer, mode: event.mode, timings: event.timings, pending: false });
    }, current.signal);
    patch((m) => (m.pending ? { pending: false, error: "La réponse a été interrompue avant la fin." } : {}));
  } catch (error) {
    const reason = current.signal.reason;
    if (reason === "reset") return;
    let message = "Le Coach Assistant est momentanément indisponible. Réessayez.";
    if (current.signal.aborted && reason === "timeout") message = "Délai d'attente dépassé : la réponse a pris trop de temps. Réessayez ou reformulez plus simplement.";
    else if (current.signal.aborted) message = "Génération arrêtée.";
    else if (error instanceof AssistantError) message = error.message;
    else if (error instanceof TypeError) message = "Serveur FootPerf injoignable. Vérifiez que l'API est démarrée.";
    patch({ pending: false, error: message });
  } finally {
    window.clearTimeout(timer);
    if (controller === current) controller = null;
  }
}
