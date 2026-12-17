import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { ChevronRight } from "lucide-react";
import { Link } from "react-router-dom";
import type { MatchResult } from "../../types";

/** Motif de terrain discret (SVG vectoriel, aucun fichier lourd). */
export function PitchPattern({ className = "" }: { className?: string }) {
  return (
    <svg className={`pitch-pattern ${className}`} viewBox="0 0 400 260" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth="1.4">
        <rect x="8" y="8" width="384" height="244" rx="4" />
        <line x1="200" y1="8" x2="200" y2="252" />
        <circle cx="200" cy="130" r="36" />
        <circle cx="200" cy="130" r="2.5" fill="currentColor" />
        <rect x="8" y="70" width="58" height="120" />
        <rect x="8" y="102" width="22" height="56" />
        <rect x="334" y="70" width="58" height="120" />
        <rect x="370" y="102" width="22" height="56" />
        <path d="M66 106 A 30 30 0 0 1 66 154" />
        <path d="M334 106 A 30 30 0 0 0 334 154" />
      </g>
    </svg>
  );
}

export function greeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Bonjour";
  if (hour < 18) return "Bon après-midi";
  return "Bonsoir";
}

/** Bannière d'accueil commune aux tableaux de bord. */
export function DashHero({
  eyebrow,
  title,
  subtitle,
  avatar,
  chips,
  side,
  className = "",
  children,
}: {
  eyebrow?: ReactNode;
  title: ReactNode;
  subtitle?: ReactNode;
  avatar?: ReactNode;
  chips?: ReactNode;
  side?: ReactNode;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <section className={`dash-hero ${className}`}>
      <PitchPattern />
      <div className="dash-hero-main">
        {avatar}
        <div className="dash-hero-copy">
          {eyebrow && <span className="dash-hero-eyebrow">{eyebrow}</span>}
          <h1>{title}</h1>
          {subtitle && <p>{subtitle}</p>}
          {chips && <div className="dash-hero-chips">{chips}</div>}
        </div>
      </div>
      {side && <div className="dash-hero-side">{side}</div>}
      {children}
    </section>
  );
}

/** Panneau de tableau de bord : titre, sous-titre, actions ; span = largeur sur la grille de 12 colonnes. */
export function Panel({
  title,
  subtitle,
  icon: Icon,
  actions,
  span = 6,
  className = "",
  children,
}: {
  title: string;
  subtitle?: ReactNode;
  icon?: LucideIcon;
  actions?: ReactNode;
  span?: 3 | 4 | 5 | 6 | 7 | 8 | 9 | 12;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={`panel-card dash-panel span-${span} ${className}`}>
      <header className="dash-panel-head">
        <div>
          <h3>
            {Icon && <span className="dash-panel-icon"><Icon size={14} strokeWidth={2.2} /></span>}
            {title}
          </h3>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {actions && <div className="dash-panel-actions">{actions}</div>}
      </header>
      <div className="dash-panel-body">{children}</div>
    </section>
  );
}

export function PanelLink({ to, children = "Détail" }: { to: string; children?: ReactNode }) {
  return (
    <Link className="panel-link dash-panel-link" to={to}>
      {children} <ChevronRight size={13} />
    </Link>
  );
}

export interface QuickAction {
  to: string;
  label: string;
  description?: string;
  icon: LucideIcon;
}

/** Raccourcis : uniquement des liens vers des pages reellement accessibles au profil. */
export function QuickActions({ items, label = "Accès rapides" }: { items: QuickAction[]; label?: string }) {
  if (!items.length) return null;
  return (
    <nav className="quick-actions" aria-label={label}>
      {items.map(({ to, label: text, description, icon: Icon }) => (
        <Link key={to + text} to={to} className="quick-action">
          <span className="quick-action-icon"><Icon size={16} /></span>
          <span className="quick-action-copy">
            <strong>{text}</strong>
            {description && <small>{description}</small>}
          </span>
          <ChevronRight size={14} className="quick-action-arrow" />
        </Link>
      ))}
    </nav>
  );
}

/** Selecteur segmente accessible (filtres et choix d'indicateur qui modifient reellement l'affichage). */
export function Segmented<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
  label: string;
}) {
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          className={value === option.value ? "is-active" : ""}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

const FORM_LABEL: Record<MatchResult, string> = { W: "V", D: "N", L: "D" };
const FORM_TITLE: Record<MatchResult, string> = { W: "Victoire", D: "Match nul", L: "Défaite" };

/** Serie de forme (derniers resultats reels). */
export function FormStrip({ results }: { results: { result: MatchResult; title?: string }[] }) {
  if (!results.length) return null;
  return (
    <span className="form-strip" aria-label="Forme récente">
      {results.map((r, i) => (
        <span key={i} className={`form-dot form-${r.result}`} title={r.title ? `${FORM_TITLE[r.result]} — ${r.title}` : FORM_TITLE[r.result]}>
          {FORM_LABEL[r.result]}
        </span>
      ))}
    </span>
  );
}

/** Barre de progression horizontale (valeur reelle, bornee a 100 %). */
export function Meter({ value, max = 100, tone = "green", label }: { value: number | null; max?: number; tone?: "green" | "amber" | "red" | "blue" | "slate"; label?: string }) {
  if (value === null) return <span className="meter meter-empty" aria-label={label ? `${label} : donnée indisponible` : undefined} />;
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <span className={`meter meter-${tone}`} role="meter" aria-valuenow={value} aria-valuemin={0} aria-valuemax={max} aria-label={label}>
      <i style={{ width: `${pct}%` }} />
    </span>
  );
}

/** Squelette de chargement d'un tableau de bord. */
export function DashSkeleton() {
  return (
    <div className="dash-skeleton" role="status" aria-label="Chargement du tableau de bord">
      <div className="skeleton" style={{ height: 132 }} />
      <div className="dash-skeleton-kpis">
        {Array.from({ length: 6 }, (_, i) => <div key={i} className="skeleton" style={{ height: 98 }} />)}
      </div>
      <div className="dash-skeleton-grid">
        <div className="skeleton" style={{ height: 300 }} />
        <div className="skeleton" style={{ height: 300 }} />
      </div>
    </div>
  );
}

/** Moyenne des valeurs presentes ; null si aucune valeur (jamais zero par defaut). */
export function mean(values: (number | null | undefined)[]): number | null {
  const present = values.filter((v): v is number => v !== null && v !== undefined);
  return present.length ? present.reduce((s, v) => s + v, 0) / present.length : null;
}

export function sum(values: (number | null | undefined)[]): number | null {
  const present = values.filter((v): v is number => v !== null && v !== undefined);
  return present.length ? present.reduce((s, v) => s + v, 0) : null;
}

/** Variation entre deux valeurs reelles ; null si l'une manque. */
export function diff(current: number | null | undefined, previous: number | null | undefined, digits = 1): number | null {
  if (current === null || current === undefined || previous === null || previous === undefined) return null;
  const factor = 10 ** digits;
  return Math.round((current - previous) * factor) / factor;
}

export function round(value: number | null | undefined, digits = 1): number | null {
  if (value === null || value === undefined) return null;
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

export const fr = (value: number | null | undefined, digits = 1) =>
  value === null || value === undefined ? null : value.toLocaleString("fr-FR", { maximumFractionDigits: digits });
