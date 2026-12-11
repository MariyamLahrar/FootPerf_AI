import {
  Activity,
  BatteryCharging,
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
  staff: [
    {
      title: "MENU PRINCIPAL",
      items: [
        { label: "Vue d’ensemble", path: "", icon: LayoutDashboard },
        { label: "Équipes affectées", path: "equipes", icon: Activity },
        { label: "Joueurs", path: "joueurs", icon: UsersRound },
        { label: "Matchs", path: "matchs", icon: CalendarDays },
        { label: "Entraînements", path: "entrainements", icon: Dumbbell },
        { label: "Performances", path: "performances", icon: ChartNoAxesCombined },
        { label: "Fatigue", path: "fatigue", icon: HeartPulse },
        { label: "Prédictions", path: "predictions", icon: BrainCircuit },
        { label: "Rapports", path: "rapports", icon: FileBarChart },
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

export function isModuleAllowed(role: UserRole, module: string): boolean {
  return navigationItems(role).some((item) => item.path === module);
}
