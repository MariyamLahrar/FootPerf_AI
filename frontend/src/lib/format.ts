import type {
  AbsenceType,
  AttendanceStatus,
  Intensity,
  MatchResult,
  MatchStatus,
  Position,
  SportStatus,
  StaffProfile,
  StaffStatus,
  StrongFoot,
  TrainingStatus,
  TrainingType,
  User,
  UserRole,
} from "../types";

export const roleLabels: Record<UserRole, string> = {
  admin: "Administrateur",
  staff: "Staff technique",
  player: "Joueur",
};

export const positionLabels: Record<Position, string> = {
  GK: "Gardien",
  CB: "Défenseur central",
  LB: "Latéral gauche",
  RB: "Latéral droit",
  DM: "Milieu défensif",
  CM: "Milieu central",
  AM: "Milieu offensif",
  LW: "Ailier gauche",
  RW: "Ailier droit",
  ST: "Attaquant",
};

export const positionGroups: Record<Position, string> = {
  GK: "Gardiens", CB: "Défenseurs", LB: "Défenseurs", RB: "Défenseurs", DM: "Milieux",
  CM: "Milieux", AM: "Milieux", LW: "Attaquants", RW: "Attaquants", ST: "Attaquants",
};

export const staffProfileLabels: Record<StaffProfile, string> = {
  coach: "Entraîneur",
  physical_trainer: "Préparateur physique",
  performance_analyst: "Analyste de performance",
  medical: "Staff médical",
};

export const staffStatusLabels: Record<StaffStatus, string> = {
  active: "Actif",
  inactive: "Inactif",
  archived: "Archivé",
};

/** Libelles des permissions STAFF (backend : app/permissions/scopes.py, docs/staff-permissions.md). */
export const capabilityLabels: Record<string, string> = {
  view_team: "Consulter ses équipes et l’effectif",
  view_performance: "Consulter statistiques et performances",
  manage_matches: "Créer et modifier les matchs",
  manage_lineup: "Gérer les compositions",
  edit_match_stats: "Saisir les statistiques de match",
  manage_training: "Planifier les entraînements",
  record_attendance: "Enregistrer les présences",
  edit_physical_data: "Saisir / importer les données physiques",
  view_load: "Consulter la charge physique",
  view_wellness: "Consulter le bien-être",
  view_wellness_comments: "Lire les commentaires de bien-être",
  view_availability: "Consulter la disponibilité",
  manage_availability: "Gérer les absences non médicales",
  view_medical: "Consulter les dossiers médicaux",
  edit_medical: "Mettre à jour les dossiers médicaux",
  view_reports: "Exporter les rapports",
};

export const sportStatusLabels: Record<SportStatus, string> = {
  professional: "Professionnel",
  amateur: "Amateur",
  academy: "Formation",
  loaned: "Prêté",
};

export const footLabels: Record<StrongFoot, string> = { left: "Gauche", right: "Droit", both: "Les deux" };

export const absenceLabels: Record<AbsenceType, string> = {
  medical: "Médical (confidentiel)",
  suspension: "Suspension",
  authorized: "Absence autorisée",
  international: "Sélection",
  personal: "Motif personnel",
};

export const matchStatusLabels: Record<MatchStatus, string> = {
  scheduled: "Programmé",
  played: "Joué",
  postponed: "Reporté",
  cancelled: "Annulé",
};

export const resultLabels: Record<MatchResult, string> = { W: "Victoire", D: "Nul", L: "Défaite" };

export const trainingTypeLabels: Record<TrainingType, string> = {
  technical: "Technique",
  tactical: "Tactique",
  physical: "Physique",
  recovery: "Récupération",
  match_prep: "Préparation match",
};

export const intensityLabels: Record<Intensity, string> = { low: "Faible", medium: "Modérée", high: "Élevée" };

export const trainingStatusLabels: Record<TrainingStatus, string> = {
  planned: "Planifiée",
  completed: "Réalisée",
  cancelled: "Annulée",
};

export const attendanceLabels: Record<AttendanceStatus, string> = {
  present: "Présent",
  late: "En retard",
  absent: "Absent",
  excused: "Excusé",
};

export function options<T extends string>(labels: Record<T, string>): { value: T; label: string }[] {
  return (Object.keys(labels) as T[]).map((value) => ({ value, label: labels[value] }));
}

export function displayName(user: Pick<User, "email"> & Partial<Pick<User, "first_name" | "last_name">>): string {
  const name = [user.first_name, user.last_name].filter(Boolean).join(" ");
  return name || user.email.split("@")[0];
}

export function initials(value: string): string {
  const words = value.replace(/@.*/, "").split(/[\s._-]+/).filter(Boolean);
  const letters = words.length > 1 ? words[0][0] + words[1][0] : value.slice(0, 2);
  return letters.toUpperCase();
}

const dateFormatter = new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "short", year: "numeric" });
const dateTimeFormatter = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
});
const shortDateFormatter = new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "short" });
const timeFormatter = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });
const weekdayFormatter = new Intl.DateTimeFormat("fr-FR", { weekday: "short", day: "2-digit", month: "short" });

export const formatDate = (value: string) => dateFormatter.format(new Date(value));
export const formatDateTime = (value: string) => dateTimeFormatter.format(new Date(value));
export const formatShortDate = (value: string) => shortDateFormatter.format(new Date(value));
export const formatTime = (value: string) => timeFormatter.format(new Date(value));
export const formatWeekday = (value: string) => weekdayFormatter.format(new Date(value));

export function formatNumber(value: number | null | undefined, digits = 0, suffix = ""): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${value.toLocaleString("fr-FR", { maximumFractionDigits: digits, minimumFractionDigits: 0 })}${suffix}`;
}

export function formatPercent(value: number | null | undefined): string {
  return formatNumber(value, 1, " %");
}

export function relativeTime(value: string): string {
  const seconds = Math.round((Date.now() - new Date(value).getTime()) / 1000);
  if (seconds < 60) return "à l’instant";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `il y a ${minutes} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `il y a ${hours} h`;
  const days = Math.round(hours / 24);
  if (days < 30) return `il y a ${days} j`;
  return formatDate(value);
}

/** Valeur ISO (UTC) -> valeur d'un champ datetime-local (heure locale). */
export function toLocalInput(value: string | null | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

/** Valeur d'un champ datetime-local -> ISO avec fuseau. */
export function fromLocalInput(value: string): string {
  return new Date(value).toISOString();
}

export function todayIso(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

export function currentSeason(): string {
  const now = new Date();
  const start = now.getMonth() >= 6 ? now.getFullYear() : now.getFullYear() - 1;
  return `${start}-${start + 1}`;
}

/** Convertit un fichier image en data URL (limite ~400 Ko). */
export function readImage(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    if (!file.type.startsWith("image/")) {
      reject(new Error("Le fichier doit être une image."));
      return;
    }
    if (file.size > 400_000) {
      reject(new Error("L’image ne doit pas dépasser 400 Ko."));
      return;
    }
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Lecture de l’image impossible."));
    reader.readAsDataURL(file);
  });
}
