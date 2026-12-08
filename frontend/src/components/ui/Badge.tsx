import type { ReactNode } from "react";
import type { MatchResult } from "../../types";

export type BadgeTone = "green" | "blue" | "amber" | "red" | "slate" | "violet" | "navy";

export function Badge({ tone = "slate", children, dot = false }: { tone?: BadgeTone; children: ReactNode; dot?: boolean }) {
  return (
    <span className={`badge badge-${tone}`}>
      {dot && <i />}
      {children}
    </span>
  );
}

export function DemoBadge() {
  return (
    <span className="demo-badge" title="Donnée synthétique de démonstration">
      DÉMO
    </span>
  );
}

const resultTones: Record<MatchResult, BadgeTone> = { W: "green", D: "amber", L: "red" };
const resultShort: Record<MatchResult, string> = { W: "V", D: "N", L: "D" };

export function ResultPill({ result }: { result: MatchResult | null }) {
  if (!result) return <span className="result-pill result-none">—</span>;
  return <span className={`result-pill badge-${resultTones[result]}`}>{resultShort[result]}</span>;
}
