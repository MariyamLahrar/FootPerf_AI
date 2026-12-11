import {
  Activity,
  BatteryCharging,
  BatteryLow,
  CalendarRange,
  Gauge,
  GitCompareArrows,
  Stethoscope,
  TriangleAlert,
  UserCheck,
  Bell,
  Bot,
  BrainCircuit,
  CalendarDays,
  ChartNoAxesCombined,
  ClipboardList,
  Dumbbell,
  FileBarChart,
  HeartPulse,
  LayoutDashboard,
  Lightbulb,
  type LucideIcon,
  Settings,
  Shield,
  Target,
  UserRound,
  Users,
  UsersRound,
} from "lucide-react";
import type { UserRole } from "../types";

export interface NavigationItem {
  label: string;
  path: string;
  icon: LucideIcon;
  /** Module present dans le cahier des charges mais pas encore disponible. */
  soon?: boolean;
  /** Espace STAFF : module backend (GET /staff-space/me -> modules) requis pour afficher l'entree. */
  module?: string;
}

export interface NavigationSection {
  title: string;
  items: NavigationItem[];
}

export const navigationByRole: Record<UserRole, NavigationSection[]> = {
  admin: [
    { title: "PILOTAGE", items: [{ label: "Vue d’ensemble", path: "", icon: LayoutDashboard }] },
    {
      title: "EFFECTIF",
      items: [
        { label: "Équipes", path: "equipes", icon: Shield },
        { label: "Joueurs", path: "joueurs", icon: UsersRound },
        { label: "Staff", path: "staff", icon: ClipboardList },
      ],
    },
    {
      title: "ACTIVITÉ SPORTIVE",
      items: [
        { label: "Matchs", path: "matchs", icon: CalendarDays },
        { label: "Entraînements", path: "entrainements", icon: Dumbbell },
      ],
    },
    {
      title: "ANALYSE",
      items: [
        { label: "Performances", path: "performances", icon: ChartNoAxesCombined },
        { label: "Disponibilité", path: "disponibilite", icon: HeartPulse },
        { label: "Prédictions IA", path: "predictions", icon: BrainCircuit, soon: true },
        { label: "Alertes", path: "alertes", icon: Bell, soon: true },
      ],
    },
    {
      title: "ADMINISTRATION",
      items: [
        { label: "Utilisateurs", path: "utilisateurs", icon: Users },
        { label: "Rapports", path: "rapports", icon: FileBarChart },
        { label: "Paramètres", path: "parametres", icon: Settings },
      ],
    },
  ],
  // Espace STAFF : chaque entree est rattachee a un module backend ; AppShell n'affiche que les modules autorises.
  staff: [
    {
      title: "ESPACE DE TRAVAIL",
      items: [
        { label: "Tableau de bord", path: "", icon: LayoutDashboard, module: "overview" },
        { label: "Mes équipes", path: "equipes", icon: Shield, module: "teams" },
        { label: "Calendrier", path: "calendrier", icon: CalendarRange, module: "calendar" },
      ],
    },
    {
      title: "GESTION SPORTIVE",
      items: [
        { label: "Joueurs", path: "joueurs", icon: UsersRound, module: "players" },
        { label: "Matchs", path: "matchs", icon: CalendarDays, module: "matches" },
        { label: "Entraînements", path: "entrainements", icon: Dumbbell, module: "trainings" },
        { label: "Disponibilité", path: "disponibilite", icon: UserCheck, module: "availability" },
      ],
    },
    {
      title: "ANALYSE",
      items: [
        { label: "Statistiques", path: "statistiques", icon: ChartNoAxesCombined, module: "statistics" },
        { label: "Performances", path: "performances", icon: Activity, module: "performance" },
        { label: "Comparaisons", path: "comparaisons", icon: GitCompareArrows, module: "comparison" },
        { label: "Rapports", path: "rapports", icon: FileBarChart, module: "reports" },
      ],
    },
    {
      title: "SUIVI PHYSIQUE",
      items: [
        { label: "Charge physique", path: "charge", icon: Gauge, module: "load" },
        { label: "Fatigue", path: "fatigue", icon: BatteryLow, module: "fatigue" },
        { label: "Bien-être", path: "bien-etre", icon: HeartPulse, module: "wellness" },
        { label: "Récupération", path: "recuperation", icon: BatteryCharging, module: "recovery" },
      ],
    },
    {
      title: "SUIVI MÉDICAL",
      items: [
        { label: "Blessures", path: "blessures", icon: Stethoscope, module: "injuries" },
        { label: "Suivi médical", path: "suivi-medical", icon: ClipboardList, module: "medical" },
      ],
    },
    {
      title: "ACCOMPAGNEMENT",
      items: [
        { label: "Alertes", path: "alertes", icon: TriangleAlert, module: "alerts" },
        { label: "Notifications", path: "notifications", icon: Bell, module: "notifications" },
        { label: "Coach Assistant", path: "assistant", icon: Bot, module: "assistant" },
      ],
    },
    {
      title: "COMPTE",
      items: [
        { label: "Mon profil", path: "profil", icon: UserRound, module: "profile" },
        { label: "Paramètres", path: "parametres", icon: Settings, module: "settings" },
      ],
    },
  ],
  player: [
    {
      title: "MON ESPACE",
      items: [
        { label: "Tableau de bord", path: "", icon: LayoutDashboard },
        { label: "Mon profil", path: "profil", icon: UserRound },
      ],
    },
    {
      title: "PERFORMANCES SPORTIVES",
      items: [
        { label: "Mes statistiques", path: "statistiques", icon: ChartNoAxesCombined },
        { label: "Mes performances", path: "performances", icon: Activity },
        { label: "Mes matchs", path: "matchs", icon: CalendarDays },
        { label: "Mes entraînements", path: "entrainements", icon: Dumbbell },
      ],
    },
    {
      title: "SANTÉ ET BIEN-ÊTRE",
      items: [
        { label: "Mon bien-être", path: "bien-etre", icon: HeartPulse },
        { label: "Ma récupération", path: "recuperation", icon: BatteryCharging },
      ],
    },
    {
      title: "ACCOMPAGNEMENT",
      items: [
        { label: "Mes objectifs", path: "objectifs", icon: Target },
        { label: "Mes recommandations", path: "recommandations", icon: Lightbulb },
        { label: "Mes notifications", path: "notifications", icon: Bell },
        { label: "Coach Assistant", path: "assistant", icon: Bot },
      ],
    },
    { title: "COMPTE", items: [{ label: "Paramètres", path: "parametres", icon: Settings }] },
  ],
};

export function navigationItems(role: UserRole): NavigationItem[] {
  return navigationByRole[role].flatMap((section) => section.items);
}

/** Filtre les sections selon les modules autorises (sections vides masquees). */
export function filterSections(sections: NavigationSection[], modules: readonly string[] | null): NavigationSection[] {
  if (modules === null) return sections.map((section) => ({ ...section, items: section.items.filter((item) => !item.module) }));
  return sections
    .map((section) => ({ ...section, items: section.items.filter((item) => !item.module || modules.includes(item.module)) }))
    .filter((section) => section.items.length > 0);
}

export function isModuleAllowed(role: UserRole, module: string): boolean {
  return navigationItems(role).some((item) => item.path === module);
}
