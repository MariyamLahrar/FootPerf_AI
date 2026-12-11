import { useState, type ReactNode } from "react";
import { FileSpreadsheet, FileText, Lock } from "lucide-react";
import { Link } from "react-router-dom";
import { Avatar } from "../ui/Avatar";
import { Badge } from "../ui/Badge";
import { EmptyState } from "../ui/EmptyState";
import { SelectInput } from "../ui/Field";
import { QueryState } from "../ui/QueryState";
import { useToast } from "../ui/Toast";
import { apiErrorMessage, downloadFile } from "../../lib/api";
import type { Params } from "../../lib/adminApi";
import { formatDate, positionLabels } from "../../lib/format";
import { useStaffContext, type StaffAvailability, type StaffModule } from "../../lib/staffApi";
import type { Position } from "../../types";
import "./staff.css";

/** Valeur absente : jamais remplacee par zero. */
export function dash(value: number | string | null | undefined, suffix = "", digits = 1): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return `${Number.isInteger(value) ? value : value.toFixed(digits)}${suffix}`;
  return `${value}${suffix}`;
}

/** Affiche le module seulement si le profil du membre l'autorise (le serveur controle aussi chaque appel). */
export function StaffGate({ module, children }: { module: StaffModule; children: ReactNode }) {
  const context = useStaffContext();
  return (
    <QueryState isLoading={context.isLoading} error={context.error} onRetry={() => void context.refetch()} label="Chargement de vos permissions">
      {context.hasModule(module) ? (
        children
      ) : (
        <div className="module-page">
          <section className="panel-card staff-locked">
            <Lock size={22} />
            <EmptyState
              title="Module non autorisé pour votre profil"
              description="Votre profil STAFF ne donne pas accès à ce module. Les permissions sont attribuées par l’administrateur."
            />
          </section>
        </div>
      )}
    </QueryState>
  );
}

const availabilityTones = { available: "green", limited: "amber", unavailable: "red" } as const;

export function StaffAvailabilityBadge({ availability, withDate = false }: { availability: StaffAvailability; withDate?: boolean }) {
  return (
    <Badge tone={availabilityTones[availability.status]} dot>
      {availability.label}
      {withDate && availability.until ? ` · jusqu’au ${formatDate(availability.until)}` : ""}
    </Badge>
  );
}

export function TeamSelect({ value, onChange, allLabel = "Toutes mes équipes" }: { value: string; onChange: (value: string) => void; allLabel?: string }) {
  const { teamOptions } = useStaffContext();
  if (teamOptions.length <= 1 && !value) return null;
  return <SelectInput aria-label="Équipe" value={value} placeholder={allLabel} options={teamOptions} onChange={(e) => onChange(e.target.value)} />;
}

export function PlayerLink({ id, name, photo, sub }: { id: string; name: string; photo?: string | null; sub?: ReactNode }) {
  return (
    <Link to={`/staff/joueurs/${id}`} className="user-cell link-cell">
      <Avatar name={name} src={photo ?? null} size="sm" />
      <div>
        <strong>{name}</strong>
        {sub && <small>{sub}</small>}
      </div>
    </Link>
  );
}

export function positionText(position: Position | null | undefined): string {
  return position ? positionLabels[position] : "—";
}

/** Boutons d'export PDF / CSV : memes permissions que l'API (le serveur refuse sinon). */
export function ExportButtons({ path, params, compact = false }: { path: string; params?: Params; compact?: boolean }) {
  const toast = useToast();
  const [pending, setPending] = useState<"pdf" | "csv" | null>(null);
  async function run(format: "pdf" | "csv") {
    setPending(format);
    try {
      const filename = await downloadFile(path, { params: { ...params, format } });
      toast.success(`Export téléchargé : ${filename}`);
    } catch (error) {
      toast.error(apiErrorMessage(error, "Export impossible."));
    } finally {
      setPending(null);
    }
  }
  return (
    <div className="export-buttons">
      <button type="button" className={`btn btn-ghost${compact ? " btn-sm" : ""}`} disabled={pending !== null} onClick={() => void run("pdf")}>
        {pending === "pdf" ? <span className="button-spinner" /> : <FileText size={15} />} PDF
      </button>
      <button type="button" className={`btn btn-ghost${compact ? " btn-sm" : ""}`} disabled={pending !== null} onClick={() => void run("csv")}>
        {pending === "csv" ? <span className="button-spinner" /> : <FileSpreadsheet size={15} />} CSV
      </button>
    </div>
  );
}

export function Disclaimer({ children }: { children: ReactNode }) {
  return <p className="staff-disclaimer">{children}</p>;
}

// ------------------------------------------------------------------ terrain
/** Coordonnees (x, y en %) des 11 postes par schema ; slot 0 = gardien. y = 92 pres du but. */
export const FORMATION_SLOTS: Record<string, { x: number; y: number; position: Position }[]> = {
  "4-3-3": [
    { x: 50, y: 90, position: "GK" },
    { x: 15, y: 70, position: "LB" }, { x: 38, y: 74, position: "CB" }, { x: 62, y: 74, position: "CB" }, { x: 85, y: 70, position: "RB" },
    { x: 28, y: 50, position: "CM" }, { x: 50, y: 55, position: "DM" }, { x: 72, y: 50, position: "CM" },
    { x: 18, y: 24, position: "LW" }, { x: 50, y: 18, position: "ST" }, { x: 82, y: 24, position: "RW" },
  ],
  "4-4-2": [
    { x: 50, y: 90, position: "GK" },
    { x: 15, y: 70, position: "LB" }, { x: 38, y: 74, position: "CB" }, { x: 62, y: 74, position: "CB" }, { x: 85, y: 70, position: "RB" },
    { x: 15, y: 46, position: "LW" }, { x: 38, y: 50, position: "CM" }, { x: 62, y: 50, position: "CM" }, { x: 85, y: 46, position: "RW" },
    { x: 38, y: 20, position: "ST" }, { x: 62, y: 20, position: "ST" },
  ],
  "4-2-3-1": [
    { x: 50, y: 90, position: "GK" },
    { x: 15, y: 70, position: "LB" }, { x: 38, y: 74, position: "CB" }, { x: 62, y: 74, position: "CB" }, { x: 85, y: 70, position: "RB" },
    { x: 38, y: 56, position: "DM" }, { x: 62, y: 56, position: "DM" },
    { x: 18, y: 34, position: "LW" }, { x: 50, y: 36, position: "AM" }, { x: 82, y: 34, position: "RW" },
    { x: 50, y: 15, position: "ST" },
  ],
  "3-5-2": [
    { x: 50, y: 90, position: "GK" },
    { x: 28, y: 74, position: "CB" }, { x: 50, y: 76, position: "CB" }, { x: 72, y: 74, position: "CB" },
    { x: 10, y: 48, position: "LB" }, { x: 32, y: 52, position: "CM" }, { x: 50, y: 58, position: "DM" }, { x: 68, y: 52, position: "CM" }, { x: 90, y: 48, position: "RB" },
    { x: 38, y: 20, position: "ST" }, { x: 62, y: 20, position: "ST" },
  ],
  "3-4-3": [
    { x: 50, y: 90, position: "GK" },
    { x: 28, y: 74, position: "CB" }, { x: 50, y: 76, position: "CB" }, { x: 72, y: 74, position: "CB" },
    { x: 12, y: 50, position: "LB" }, { x: 38, y: 54, position: "CM" }, { x: 62, y: 54, position: "CM" }, { x: 88, y: 50, position: "RB" },
    { x: 18, y: 24, position: "LW" }, { x: 50, y: 18, position: "ST" }, { x: 82, y: 24, position: "RW" },
  ],
  "5-3-2": [
    { x: 50, y: 90, position: "GK" },
    { x: 8, y: 64, position: "LB" }, { x: 29, y: 74, position: "CB" }, { x: 50, y: 76, position: "CB" }, { x: 71, y: 74, position: "CB" }, { x: 92, y: 64, position: "RB" },
    { x: 28, y: 46, position: "CM" }, { x: 50, y: 50, position: "DM" }, { x: 72, y: 46, position: "CM" },
    { x: 38, y: 20, position: "ST" }, { x: 62, y: 20, position: "ST" },
  ],
  "4-1-4-1": [
    { x: 50, y: 90, position: "GK" },
    { x: 15, y: 70, position: "LB" }, { x: 38, y: 74, position: "CB" }, { x: 62, y: 74, position: "CB" }, { x: 85, y: 70, position: "RB" },
    { x: 50, y: 58, position: "DM" },
    { x: 14, y: 38, position: "LW" }, { x: 37, y: 42, position: "CM" }, { x: 63, y: 42, position: "CM" }, { x: 86, y: 38, position: "RW" },
    { x: 50, y: 16, position: "ST" },
  ],
};

export interface PitchPlayer {
  id: string;
  name: string;
  number: number | null;
  warning?: string | null;
}

/** Terrain interactif : cliquer un poste pour le selectionner, puis un joueur de la liste (ou glisser-deposer). */
export function Pitch({
  formation,
  slots,
  selected,
  editable,
  onSelect,
  onDropPlayer,
  onClear,
}: {
  formation: string;
  slots: (PitchPlayer | null)[];
  selected: number | null;
  editable: boolean;
  onSelect?: (slot: number) => void;
  onDropPlayer?: (slot: number, playerId: string) => void;
  onClear?: (slot: number) => void;
}) {
  const layout = FORMATION_SLOTS[formation] ?? FORMATION_SLOTS["4-3-3"];
  return (
    <div className="pitch" aria-label={`Terrain, schéma ${formation}`}>
      <div className="pitch-markings" aria-hidden="true">
        <span className="pitch-halfway" />
        <span className="pitch-center" />
        <span className="pitch-box pitch-box-top" />
        <span className="pitch-box pitch-box-bottom" />
      </div>
      {layout.map((spot, index) => {
        const player = slots[index];
        return (
          <button
            key={index}
            type="button"
            className={`pitch-slot${player ? " is-filled" : ""}${selected === index ? " is-selected" : ""}${player?.warning ? " has-warning" : ""}`}
            style={{ left: `${spot.x}%`, top: `${spot.y}%` }}
            disabled={!editable}
            title={player ? `${player.name}${player.warning ? ` — ${player.warning}` : ""}` : `Poste ${positionLabels[spot.position]}`}
            onClick={() => onSelect?.(index)}
            onDoubleClick={() => player && onClear?.(index)}
            onDragOver={(event) => editable && event.preventDefault()}
            onDrop={(event) => {
              const id = event.dataTransfer.getData("text/player-id");
              if (id && editable) onDropPlayer?.(index, id);
            }}
          >
            <span className="pitch-shirt">{player ? player.number ?? "?" : "+"}</span>
            <span className="pitch-name">{player ? player.name.split(" ").slice(-1)[0] : spot.position}</span>
          </button>
        );
      })}
    </div>
  );
}
