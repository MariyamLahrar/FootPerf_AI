import {
  Activity,
  Bell,
  BrainCircuit,
  CalendarDays,
  ChartNoAxesCombined,
  ClipboardList,
  Dumbbell,
  FileBarChart,
  HeartPulse,
  LayoutDashboard,
  type LucideIcon,
  Settings,
  Shield,
  Users,
  UsersRound,
} from "lucide-react";
import type { UserRole } from "../types";

export interface NavigationItem {
  label: string;
  path: string;
  icon: LucideIcon;
}

export const navigationByRole: Record<UserRole, NavigationItem[]> = {
  admin: [
    { label: "Vue d’ensemble", path: "", icon: LayoutDashboard },
    { label: "Utilisateurs", path: "utilisateurs", icon: Users },
    { label: "Staff", path: "staff", icon: Shield },
    { label: "Joueurs", path: "joueurs", icon: UsersRound },
    { label: "Équipes", path: "equipes", icon: Activity },
    { label: "Matchs", path: "matchs", icon: CalendarDays },
    { label: "Entraînements", path: "entrainements", icon: Dumbbell },
    { label: "Performances", path: "performances", icon: ChartNoAxesCombined },
    { label: "Prédictions IA", path: "predictions", icon: BrainCircuit },
    { label: "Alertes", path: "alertes", icon: Bell },
    { label: "Rapports", path: "rapports", icon: FileBarChart },
    { label: "Paramètres", path: "parametres", icon: Settings },
  ],
  staff: [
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
  player: [
    { label: "Mon espace", path: "", icon: LayoutDashboard },
    { label: "Mon profil", path: "profil", icon: Users },
    { label: "Statistiques", path: "statistiques", icon: ChartNoAxesCombined },
    { label: "Performances", path: "performances", icon: Activity },
    { label: "Entraînements", path: "entrainements", icon: Dumbbell },
    { label: "Bien-être", path: "bien-etre", icon: HeartPulse },
    { label: "Récupération", path: "recuperation", icon: ClipboardList },
    { label: "Recommandations", path: "recommandations", icon: BrainCircuit },
  ],
};

export function isModuleAllowed(role: UserRole, module: string): boolean {
  return navigationByRole[role].some((item) => item.path === module);
}
