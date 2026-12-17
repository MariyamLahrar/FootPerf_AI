import type { LucideIcon } from "lucide-react";
import { ArrowDownRight, ArrowRight, ArrowUpRight, Info } from "lucide-react";
import { Link } from "react-router-dom";
import { Sparkline } from "../charts";

type Tone = "green" | "blue" | "violet" | "amber" | "red" | "slate";
const TONE_COLORS: Record<Tone, string> = { green: "#10B981", blue: "#3B82F6", violet: "#8B5CF6", amber: "#F59E0B", red: "#EF4444", slate: "#64748B" };

export interface KpiDelta {
  /** Variation reelle par rapport a la periode precedente ; null = non calculable (rien n'est affiche). */
  value: number | null | undefined;
  suffix?: string;
  /** Libelle de la periode de reference (ex. « vs 7 j précédents »). */
  label?: string;
  /** true lorsque la baisse est favorable (fatigue, buts encaisses...). */
  invert?: boolean;
  digits?: number;
}

interface KpiCardProps {
  label: string;
  /** null / undefined = donnee absente : affiche « — », jamais zero. */
  value: string | number | null | undefined;
  icon: LucideIcon;
  tone?: Tone;
  unit?: string;
  footnote?: string;
  /** Explication de l'indicateur (infobulle accessible). */
  hint?: string;
  /** Historique reel pour la mini-courbe (au moins deux points). */
  trend?: (number | null)[];
  delta?: KpiDelta;
  to?: string;
}

function DeltaBadge({ delta }: { delta: KpiDelta }) {
  if (delta.value === null || delta.value === undefined || Number.isNaN(delta.value)) return null;
  const v = delta.value;
  const good = delta.invert ? v < 0 : v > 0;
  const tone = v === 0 ? "flat" : good ? "up" : "down";
  const Icon = v === 0 ? ArrowRight : v > 0 ? ArrowUpRight : ArrowDownRight;
  const text = `${v > 0 ? "+" : ""}${v.toLocaleString("fr-FR", { maximumFractionDigits: delta.digits ?? 1 })}${delta.suffix ?? ""}`;
  return (
    <span className={`kpi-delta kpi-delta-${tone}`} title={delta.label}>
      <Icon size={12} strokeWidth={2.4} />
      {text}
      {delta.label && <em>{delta.label}</em>}
    </span>
  );
}

export function KpiCard({ label, value, icon: Icon, tone = "green", unit, footnote, hint, trend, delta, to }: KpiCardProps) {
  const missing = value === null || value === undefined || value === "";
  const content = (
    <>
      <div className="kpi-card-top">
        <span className={`kpi-icon ${tone}`}>
          <Icon size={15} strokeWidth={2.1} />
        </span>
        <span className="kpi-label">{label}</span>
        {hint && (
          <span className="kpi-hint" tabIndex={0} aria-label={hint} data-tip={hint}>
            <Info size={12} />
          </span>
        )}
      </div>
      <div className="kpi-card-body">
        <strong className={`kpi-value${missing ? " is-missing" : ""}`}>
          {missing ? "—" : value}
          {!missing && unit && <small>{unit}</small>}
        </strong>
        {trend && <Sparkline values={trend} color={TONE_COLORS[tone]} label={`Évolution : ${label}`} />}
      </div>
      <div className="kpi-card-foot">
        {delta && <DeltaBadge delta={delta} />}
        {(footnote || missing) && <span className="kpi-footnote">{missing && !footnote ? "Donnée indisponible" : footnote}</span>}
      </div>
    </>
  );
  if (to) {
    return (
      <Link to={to} className={`kpi-card kpi-card-link tone-${tone}`} aria-label={`${label} : ${missing ? "donnée indisponible" : `${value}${unit ?? ""}`}`}>
        {content}
      </Link>
    );
  }
  return <article className={`kpi-card tone-${tone}`}>{content}</article>;
}
