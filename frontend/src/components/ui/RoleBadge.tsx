import { roleLabels } from "../../lib/format";
import type { UserRole } from "../../types";

export function RoleBadge({ role }: { role: UserRole }) {
  return <span className={`role-badge role-badge-${role}`}>{roleLabels[role]}</span>;
}

export function StatusBadge({ active }: { active: boolean }) {
  return (
    <span className={`status-badge${active ? " is-active" : ""}`}>
      <i /> {active ? "Actif" : "Désactivé"}
    </span>
  );
}
