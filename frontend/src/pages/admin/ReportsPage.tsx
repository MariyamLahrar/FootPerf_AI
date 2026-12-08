import { useState, type ReactNode } from "react";
import { useMutation } from "@tanstack/react-query";
import { BarChart3, Download, FileSpreadsheet, FileText, Shield, UsersRound } from "lucide-react";
import { SelectInput } from "../../components/ui/Field";
import { PageHeader } from "../../components/ui/PageHeader";
import { useToast } from "../../components/ui/Toast";
import { useSeasonOptions, useTeamOptions } from "../../hooks/useAdminOptions";
import { clean, type Params } from "../../lib/adminApi";
import { apiErrorMessage, downloadFile } from "../../lib/api";

function useDownload() {
  const toast = useToast();
  return useMutation({
    mutationFn: ({ url, params }: { url: string; params?: Params }) => downloadFile(url, { params: clean(params) }),
    onSuccess: (filename) => toast.success(`Fichier « ${filename} » téléchargé.`),
    onError: (error) => toast.error(apiErrorMessage(error, "Le téléchargement a échoué.")),
  });
}

function ReportCard({ icon, title, description, children, action }: { icon: ReactNode; title: string; description: string; children?: ReactNode; action: ReactNode }) {
  return (
    <section className="panel-card report-card">
      <span className="report-icon">{icon}</span>
      <div className="report-copy">
        <h3>{title}</h3>
        <p>{description}</p>
      </div>
      {children && <div className="report-filters">{children}</div>}
      <div className="report-action">{action}</div>
    </section>
  );
}

export function ReportsPage() {
  const { options: teamOptions } = useTeamOptions();
  const { seasons } = useSeasonOptions();
  const download = useDownload();
  const [playersTeam, setPlayersTeam] = useState("");
  const [statsTeam, setStatsTeam] = useState("");
  const [statsSeason, setStatsSeason] = useState("");
  const [pdfTeam, setPdfTeam] = useState("");
  const busy = (url: string) => download.isPending && download.variables?.url === url;

  const button = (url: string, label: string, params?: Params, disabled = false) => (
    <button type="button" className="btn btn-primary" disabled={disabled || download.isPending} onClick={() => download.mutate({ url, params })}>
      {busy(url) ? <span className="button-spinner" /> : <Download size={16} />} {label}
    </button>
  );

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="ADMINISTRATION"
        title="Rapports et exports"
        description="Exports générés à la demande depuis la base de données. Les CSV utilisent le séparateur « ; » (compatible Excel)."
      />
      <div className="report-grid">
        <ReportCard
          icon={<UsersRound size={20} />}
          title="Joueurs (CSV)"
          description="Identité sportive, équipe, poste, statut et disponibilité de chaque joueur actif. Aucune donnée médicale."
          action={button("/reports/players.csv", "Exporter les joueurs", { team_id: playersTeam })}
        >
          <SelectInput aria-label="Équipe des joueurs" value={playersTeam} placeholder="Toutes les équipes" options={teamOptions} onChange={(e) => setPlayersTeam(e.target.value)} />
        </ReportCard>
        <ReportCard
          icon={<Shield size={20} />}
          title="Équipes (CSV)"
          description="Liste des équipes avec catégorie, saison, compétition, effectif, staff et bilan des matchs."
          action={button("/reports/teams.csv", "Exporter les équipes")}
        />
        <ReportCard
          icon={<BarChart3 size={20} />}
          title="Statistiques de matchs (CSV)"
          description="Une ligne par joueur et par match joué : minutes, buts, passes, duels, cartons, xG/xA."
          action={button("/reports/match-stats.csv", "Exporter les statistiques", { team_id: statsTeam, season: statsSeason })}
        >
          <SelectInput aria-label="Équipe des statistiques" value={statsTeam} placeholder="Toutes les équipes" options={teamOptions} onChange={(e) => setStatsTeam(e.target.value)} />
          <SelectInput aria-label="Saison des statistiques" value={statsSeason} placeholder="Toutes les saisons" options={seasons} onChange={(e) => setStatsSeason(e.target.value)} />
        </ReportCard>
        <ReportCard
          icon={<FileText size={20} />}
          title="Rapport d’équipe (PDF)"
          description="Synthèse imprimable : informations, bilan, effectif, staff et derniers matchs de l’équipe choisie."
          action={button(`/reports/teams/${pdfTeam}.pdf`, "Générer le PDF", undefined, !pdfTeam)}
        >
          <SelectInput aria-label="Équipe du rapport PDF" value={pdfTeam} placeholder="Choisir une équipe" options={teamOptions} onChange={(e) => setPdfTeam(e.target.value)} />
        </ReportCard>
      </div>
      <p className="table-footnote"><FileSpreadsheet size={14} /> Chaque export est tracé dans l’activité récente du tableau de bord.</p>
    </div>
  );
}
