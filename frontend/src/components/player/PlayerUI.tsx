import { useState, type ReactNode } from "react";
import axios from "axios";
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Bell,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ChartNoAxesCombined,
  Dumbbell,
  HeartPulse,
  Info,
  Stethoscope,
  Target,
  TriangleAlert,
  UserCheck,
  UserX,
} from "lucide-react";
import type { ApiErrorResponse, Availability } from "../../types";
import type { Trend } from "../../lib/playerApi";
import { absenceLabels, formatDate } from "../../lib/format";
import { Badge } from "../ui/Badge";
import { QueryState } from "../ui/QueryState";

/** Vrai si le compte joueur n'est relie a aucun profil sportif. */
export function isProfileMissing(error: unknown): boolean {
  return axios.isAxiosError<ApiErrorResponse>(error) && error.response?.status === 404 && error.response.data?.error?.code === "player_profile_missing";
}

/** Etat de chargement commun aux pages joueur, avec un message dedie si aucun profil n'est relie. */
export function PlayerQuery({ isLoading, error, onRetry, children }: { isLoading: boolean; error: unknown; onRetry?: () => void; children: ReactNode }) {
  if (isProfileMissing(error)) {
    return (
      <div className="player-unlinked">
        <span><UserX size={26} /></span>
        <h3>Profil sportif non relié</h3>
        <p>Votre compte n’est pas encore associé à une fiche joueur. Contactez l’administrateur du club pour activer votre espace.</p>
      </div>
    );
  }
  return (
    <QueryState isLoading={isLoading} error={error} onRetry={onRetry}>
      {children}
    </QueryState>
  );
}

/** Valeur ou tiret : une donnee absente n'est jamais remplacee par zero. */
export function show(value: number | string | null | undefined, suffix = "", digits = 1): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return `${value.toLocaleString("fr-FR", { maximumFractionDigits: digits })}${suffix}`;
  return `${value}${suffix}`;
}

export function TrendBadge({ trend, lowerIsBetter = false, neutral = false }: { trend: Trend; lowerIsBetter?: boolean; neutral?: boolean }) {
  if (!trend) return <span className="trend trend-none">—</span>;
  if (trend === "stable") return <span className="trend trend-stable"><ArrowRight size={13} /> Stable</span>;
  const good = (trend === "up") !== lowerIsBetter;
  const Icon = trend === "up" ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={`trend ${neutral ? "trend-stable" : good ? "trend-good" : "trend-bad"}`}>
      <Icon size={13} /> {trend === "up" ? "Hausse" : "Baisse"}
    </span>
  );
}

export function ProgressBar({ value, tone = "green", label }: { value: number | null; tone?: "green" | "amber" | "red" | "blue" | "navy"; label?: string }) {
  const width = value === null ? 0 : Math.max(0, Math.min(100, value));
  return (
    <div className="progress" role="progressbar" aria-valuenow={value ?? undefined} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
      <span className={`progress-fill progress-${tone}`} style={{ width: `${width}%` }} />
    </div>
  );
}

export function scoreTone(score: number | null): "green" | "amber" | "red" | "navy" {
  if (score === null) return "navy";
  if (score >= 75) return "green";
  if (score >= 50) return "amber";
  return "red";
}

export function AvailabilityBadge({ availability }: { availability: Availability }) {
  if (availability.status === "available") return <Badge tone="green" dot>Disponible</Badge>;
  const reason = availability.reason ? absenceLabels[availability.reason] : "Indisponible";
  return (
    <Badge tone="red" dot>
      {reason}
      {availability.until ? ` · jusqu’au ${formatDate(availability.until)}` : ""}
    </Badge>
  );
}

const notificationIcons: Record<string, typeof Bell> = {
  match: CalendarDays,
  training: Dumbbell,
  wellness: HeartPulse,
  goal: Target,
  stats: ChartNoAxesCombined,
  availability: UserCheck,
  followup: Stethoscope,
  alert: TriangleAlert,
};

export function NotificationIcon({ kind }: { kind: string }) {
  const Icon = notificationIcons[kind] ?? Bell;
  return <span className={`notif-icon notif-${kind}`}><Icon size={15} /></span>;
}

/** Bloc repliable listant les regles de calcul utilisees (transparence, pas d'IA). */
export function RulesNote({ rules, title = "Règles de calcul" }: { rules: string[]; title?: string }) {
  if (!rules.length) return null;
  return (
    <details className="rules-note">
      <summary><Info size={14} /> {title}</summary>
      <ul>
        {rules.map((rule) => <li key={rule}>{rule}</li>)}
      </ul>
    </details>
  );
}

/** Boutons de selection 1 a 5 avec libelles extremes. */
export function ScaleSelector({
  value,
  onChange,
  low,
  high,
  name,
  invert = false,
}: {
  value: number;
  onChange: (value: number) => void;
  low: string;
  high: string;
  name: string;
  invert?: boolean;
}) {
  return (
    <div className="scale-selector" role="radiogroup" aria-label={name}>
      <div className="scale-buttons">
        {[1, 2, 3, 4, 5].map((n) => {
          const quality = invert ? 6 - n : n;
          return (
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={value === n}
              aria-label={`${name} ${n} sur 5`}
              className={`scale-button scale-q${quality}${value === n ? " is-selected" : ""}`}
              onClick={() => onChange(n)}
            >
              {n}
            </button>
          );
        })}
      </div>
      <div className="scale-legend"><span>{low}</span><span>{high}</span></div>
    </div>
  );
}

export interface CalendarMark {
  tone: "green" | "amber" | "red" | "blue" | "navy" | "slate";
  label: string;
}

const monthFormatter = new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric" });

function isoDay(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

/** Calendrier mensuel simple : chaque jour peut porter une ou plusieurs pastilles. */
export function MonthCalendar({ marks, initial }: { marks: Record<string, CalendarMark[]>; initial?: Date }) {
  const [cursor, setCursor] = useState(() => {
    const base = initial ?? new Date();
    return new Date(base.getFullYear(), base.getMonth(), 1);
  });
  const first = new Date(cursor.getFullYear(), cursor.getMonth(), 1);
  const offset = (first.getDay() + 6) % 7; // lundi en premier
  const daysInMonth = new Date(cursor.getFullYear(), cursor.getMonth() + 1, 0).getDate();
  const cells: (Date | null)[] = [
    ...Array.from({ length: offset }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => new Date(cursor.getFullYear(), cursor.getMonth(), i + 1)),
  ];
  const today = isoDay(new Date());
  return (
    <div className="month-calendar">
      <div className="month-calendar-head">
        <button type="button" className="icon-button" aria-label="Mois précédent" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() - 1, 1))}>
          <ChevronLeft size={16} />
        </button>
        <strong>{monthFormatter.format(cursor)}</strong>
        <button type="button" className="icon-button" aria-label="Mois suivant" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() + 1, 1))}>
          <ChevronRight size={16} />
        </button>
      </div>
      <div className="month-grid">
        {["L", "M", "M", "J", "V", "S", "D"].map((d, i) => <span key={i} className="month-weekday">{d}</span>)}
        {cells.map((date, i) => {
          if (!date) return <span key={`e${i}`} />;
          const key = isoDay(date);
          const dayMarks = marks[key] ?? [];
          return (
            <span
              key={key}
              className={`month-day${key === today ? " is-today" : ""}${dayMarks.length ? " has-marks" : ""}`}
              title={dayMarks.map((m) => m.label).join(" · ") || undefined}
            >
              {date.getDate()}
              {dayMarks.length > 0 && (
                <span className="month-dots">
                  {dayMarks.slice(0, 3).map((m, j) => <i key={j} className={`dot-${m.tone}`} />)}
                </span>
              )}
            </span>
          );
        })}
      </div>
    </div>
  );
}

/** Jour local (AAAA-MM-JJ) d'une date ISO. */
export function localDay(value: string): string {
  return value.length === 10 ? value : isoDay(new Date(value));
}

export function SectionCard({ title, icon, subtitle, actions, children, className = "" }: { title: string; icon?: ReactNode; subtitle?: string; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`panel-card section-card ${className}`}>
      <div className="panel-heading">
        <div>
          <h3>{icon} {title}</h3>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}
