import type { LucideIcon } from "lucide-react";

interface KpiCardProps {
  label: string;
  value: string | number;
  icon: LucideIcon;
  tone?: "green" | "blue" | "violet" | "amber" | "red" | "slate";
  footnote?: string;
}

export function KpiCard({ label, value, icon: Icon, tone = "green", footnote }: KpiCardProps) {
  return (
    <article className="kpi-card">
      <div className="kpi-card-top">
        <span className="kpi-label">{label}</span>
        <span className={`kpi-icon ${tone}`}>
          <Icon size={17} strokeWidth={2} />
        </span>
      </div>
      <strong className="kpi-value">{value}</strong>
      {footnote && <span className="kpi-footnote">{footnote}</span>}
    </article>
  );
}
