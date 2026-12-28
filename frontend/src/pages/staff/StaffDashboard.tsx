import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CalendarDays, ChevronRight, Shield } from "lucide-react";
import { Link } from "react-router-dom";
import { AiTeamOverviewCard } from "../../components/ai/AiInsights";
import { DashHero, DashSkeleton, greeting } from "../../components/dashboard/Dash";
import { StaffGate } from "../../components/staff/StaffUI";
import { Badge } from "../../components/ui/Badge";
import { SelectInput } from "../../components/ui/Field";
import { QueryState } from "../../components/ui/QueryState";
import { formatDateTime, formatWeekday } from "../../lib/format";
import { staffApi, useStaffContext, type StaffEvent } from "../../lib/staffApi";
import { AnalystDashboard, CoachDashboard, MedicalDashboard, PhysicalDashboard, type DashFilters } from "./StaffRoleDashboards";

const PERIODS = [
  { value: "7", label: "7 derniers jours" },
  { value: "30", label: "30 derniers jours" },
  { value: "90", label: "90 derniers jours" },
];

const PROFILE_EYEBROW: Record<string, string> = {
  coach: "Tactique · préparation des matchs · gestion collective",
  physical_trainer: "Charge · condition physique · récupération",
  performance_analyst: "Data analytics · statistiques · comparaisons",
  medical: "Disponibilité · suivi médical confidentiel",
};

export function EventCard({ event }: { event: StaffEvent }) {
  const date = new Date(event.starts_at);
  const to = event.kind === "match" ? `/staff/matchs/${event.id}` : `/staff/entrainements/${event.id}`;
  return (
    <Link to={to} className="staff-event">
      <span className="staff-event-date">
        <strong>{date.getDate()}</strong>
        <small>{formatWeekday(event.starts_at)}</small>
      </span>
      <span className="staff-event-copy">
        <strong>{event.title}</strong>
        <small>
          {formatDateTime(event.starts_at)} · {event.team_name}
          {event.kind === "match" ? (event.venue ? ` · ${event.venue}` : "") : event.location ? ` · ${event.location}` : ""}
        </small>
      </span>
      {event.kind === "match" ? <Badge tone="blue">Match</Badge> : <Badge tone="violet">Séance</Badge>}
      <ChevronRight size={16} color="#94a3b8" />
    </Link>
  );
}

export function StaffDashboard() {
  return (
    <StaffGate module="overview">
      <DashboardContent />
    </StaffGate>
  );
}

function DashboardContent() {
  const context = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const [season, setSeason] = useState("");
  const [days, setDays] = useState("30");
  const query = useQuery({
    queryKey: ["staff", "overview", teamId, season, days],
    queryFn: () => staffApi.overview({ team_id: teamId, season, days }),
    placeholderData: keepPreviousData,
  });
  const me = context.data;
  const data = query.data;
  const filters: DashFilters = { teamId, season, days };
  const profile = me?.member.profile;

  return (
    <div className="dash">
      {me && (
        <DashHero
          className="staff-welcome"
          eyebrow={PROFILE_EYEBROW[me.member.profile]}
          title={`${greeting()}, ${me.member.first_name}`}
          subtitle={me.member.responsibilities ?? "Votre espace de travail réunit les données de vos équipes affectées."}
          chips={
            <>
              <span className="hero-chip is-green staff-profile-pill"><Shield size={12} /> {me.member.profile_label}</span>
              {me.teams.map((team) => <span key={team.id} className="hero-chip">{team.name}</span>)}
              {me.teams.length === 0 && <span className="hero-chip">Aucune équipe affectée</span>}
              <span className="hero-chip"><CalendarDays size={12} /> {new Date().toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" })}</span>
            </>
          }
          side={
            <div className="filter-bar" aria-label="Filtres du tableau de bord">
              {me.teams.length > 1 && (
                <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes mes équipes" options={context.teamOptions} onChange={(e) => setTeamId(e.target.value)} />
              )}
              <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={me.seasons.map((s) => ({ value: s, label: s }))} onChange={(e) => setSeason(e.target.value)} />
              <SelectInput aria-label="Période" value={days} options={PERIODS} onChange={(e) => setDays(e.target.value)} />
            </div>
          }
        />
      )}

      {query.isLoading || !me ? (
        <DashSkeleton />
      ) : (
        <QueryState isLoading={false} error={query.error} onRetry={() => void query.refetch()}>
          {data && (
            <div className={query.isFetching ? "is-refreshing" : undefined}>
              {profile === "physical_trainer" ? (
                <PhysicalDashboard data={data} filters={filters} />
              ) : profile === "performance_analyst" ? (
                <AnalystDashboard data={data} filters={filters} />
              ) : profile === "medical" ? (
                <MedicalDashboard data={data} filters={filters} />
              ) : (
                <CoachDashboard data={data} filters={filters} />
              )}
              <div className="ai-dashboard-slot">
                <AiTeamOverviewCard teamId={teamId || undefined} />
              </div>
            </div>
          )}
        </QueryState>
      )}
    </div>
  );
}
