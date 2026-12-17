import { useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, Bot, CheckCheck, CheckCircle2, KeyRound, Lock, LogOut, Mail, Phone, Shield, ShieldCheck, Sparkles, TriangleAlert, UserRound } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import { PasswordForm } from "../../components/PasswordForm";
import { NotificationIcon, RulesNote, SectionCard } from "../../components/player/PlayerUI";
import { StaffGate, TeamSelect } from "../../components/staff/StaffUI";
import { Avatar } from "../../components/ui/Avatar";
import { Badge } from "../../components/ui/Badge";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { RoleBadge } from "../../components/ui/RoleBadge";
import { useToast } from "../../components/ui/Toast";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, setAccessToken } from "../../lib/api";
import { capabilityLabels, formatDateTime, relativeTime } from "../../lib/format";
import { alertLevelLabels, alertLevelTones, staffApi, useStaffContext, type AlertLevel } from "../../lib/staffApi";

// ------------------------------------------------------------------ alertes
const categoryLabels: Record<string, string> = { load: "Charge", wellness: "Bien-être", medical: "Suivi médical", availability: "Disponibilité" };

export function StaffAlertsPage() {
  return (
    <StaffGate module="alerts">
      <AlertsContent />
    </StaffGate>
  );
}

function AlertsContent() {
  const [teamId, setTeamId] = useState("");
  const [level, setLevel] = useState("");
  const [category, setCategory] = useState("");
  const query = useQuery({ queryKey: ["staff", "alerts", teamId], queryFn: () => staffApi.alerts({ team_id: teamId }), placeholderData: keepPreviousData });
  const data = query.data;
  const items = (data?.items ?? []).filter((a) => (!level || a.level === level) && (!category || a.category === category));
  const categories = [...new Set((data?.items ?? []).map((a) => a.category))];
  return (
    <div className="module-page">
      <PageHeader eyebrow="ACCOMPAGNEMENT" title="Alertes" description="Alertes produites par des règles documentées et visibles. Aucune prédiction, aucun diagnostic." actions={<TeamSelect value={teamId} onChange={setTeamId} />} />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {data && (
          <div className="staff-stack">
            <div className="kpi-grid kpi-grid-4">
              {(["critical", "attention", "info"] as AlertLevel[]).map((l) => (
                <KpiCard key={l} label={alertLevelLabels[l]} value={data.counts[l]} icon={TriangleAlert} tone={alertLevelTones[l] === "blue" ? "blue" : alertLevelTones[l] === "amber" ? "amber" : "red"} />
              ))}
              <KpiCard label="Total" value={data.items.length} icon={ShieldCheck} tone="slate" />
            </div>
            <section className="panel-card staff-section">
              <div className="filter-bar" style={{ margin: 0 }}>
                <SelectInput aria-label="Niveau" value={level} placeholder="Tous les niveaux" options={Object.entries(alertLevelLabels).map(([value, label]) => ({ value, label }))} onChange={(e) => setLevel(e.target.value)} />
                <SelectInput aria-label="Catégorie" value={category} placeholder="Toutes les catégories" options={categories.map((c) => ({ value: c, label: categoryLabels[c] ?? c }))} onChange={(e) => setCategory(e.target.value)} />
              </div>
              {items.length === 0 ? <EmptyState title="Aucune alerte" description="Aucune règle n’est déclenchée pour ces critères." /> : (
                <ul className="alert-list">
                  {items.map((a, index) => (
                    <li key={index}>
                      <span className={`alert-dot ${a.level}`} />
                      <div>
                        <strong>{a.title}{a.player_name ? " — " : ""}{a.player_id && a.player_name ? <Link to={`/staff/joueurs/${a.player_id}`}>{a.player_name}</Link> : a.player_name}</strong>
                        <small>{a.detail} · règle : {a.rule}</small>
                      </div>
                      <Badge tone="slate">{categoryLabels[a.category] ?? a.category}</Badge>
                      <Badge tone={alertLevelTones[a.level]}>{alertLevelLabels[a.level]}</Badge>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <RulesNote rules={data.rules} title="Règles de déclenchement" />
          </div>
        )}
      </QueryState>
    </div>
  );
}

// ------------------------------------------------------------------ notifications
export function StaffNotificationsPage() {
  return (
    <StaffGate module="notifications">
      <NotificationsContent />
    </StaffGate>
  );
}

function NotificationsContent() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const query = useQuery({ queryKey: ["staff", "notifications", "page", unreadOnly], queryFn: () => staffApi.notifications(unreadOnly) });
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["staff", "notifications"] });
  const readOne = useMutation({ mutationFn: staffApi.readNotification, onSuccess: invalidate });
  const readAll = useMutation({ mutationFn: staffApi.readAllNotifications, onSuccess: invalidate });
  return (
    <div className="module-page">
      <PageHeader
        eyebrow="ACCOMPAGNEMENT"
        title="Notifications"
        description="Matchs et séances à venir, changements de disponibilité, questionnaires, relances de suivi et alertes. Une même information n’est jamais notifiée deux fois."
        actions={
          <>
            <SelectInput aria-label="Filtre" value={unreadOnly ? "unread" : ""} placeholder="Toutes" options={[{ value: "unread", label: "Non lues" }]} onChange={(e) => setUnreadOnly(e.target.value === "unread")} />
            <button type="button" className="btn btn-ghost" disabled={!query.data?.unread || readAll.isPending} onClick={() => readAll.mutate()}><CheckCheck size={15} /> Tout marquer comme lu</button>
          </>
        }
      />
      <section className="panel-card staff-section">
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
          {query.data?.items.length === 0 ? <EmptyState title="Aucune notification" description="Vous êtes à jour." /> : (
            <div>
              {query.data?.items.map((n) => (
                <div key={n.id} className={`notification-row${n.read_at ? "" : " is-unread"}`}>
                  <NotificationIcon kind={n.kind} />
                  <div>
                    <strong>{n.title}</strong>
                    {n.body && <small>{n.body}</small>}
                    <small>{relativeTime(n.created_at)}{n.read_at ? ` · lue le ${formatDateTime(n.read_at)}` : ""}</small>
                  </div>
                  {n.link && <button type="button" className="btn btn-ghost btn-sm" onClick={() => { if (!n.read_at) readOne.mutate(n.id); navigate(n.link!); }}>Ouvrir</button>}
                  {!n.read_at && <button type="button" className="icon-button" title="Marquer comme lue" aria-label="Marquer comme lue" onClick={() => readOne.mutate(n.id)}><CheckCheck size={15} /></button>}
                </div>
              ))}
            </div>
          )}
        </QueryState>
      </section>
    </div>
  );
}

// ------------------------------------------------------------------ coach assistant
export function StaffAssistantPage() {
  return (
    <StaffGate module="assistant">
      <AssistantContent />
    </StaffGate>
  );
}

function AssistantContent() {
  const query = useQuery({ queryKey: ["staff", "assistant"], queryFn: staffApi.assistant });
  const data = query.data;
  return (
    <div className="module-page">
      <PageHeader eyebrow="ACCOMPAGNEMENT" title="Coach Assistant" description="Périmètre préparé pour le futur assistant. Aucune réponse n’est simulée dans cette version." />
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {data && (
          <div className="staff-stack">
            <section className="panel-card assistant-banner">
              <span className="coach-icon"><Bot size={20} /></span>
              <div>
                <h1>Assistant non connecté</h1>
                <p>{data.message}</p>
                <div className="chip-list"><span className="chip">{data.profile_label}</span>{data.teams.map((t) => <span key={t} className="chip">{t}</span>)}</div>
              </div>
            </section>
            <div className="staff-two-even">
              <SectionCard title="Données autorisées" icon={<CheckCircle2 size={15} />} subtitle="L’assistant ne pourra utiliser que ces données" className="staff-section">
                <ul className="capability-list">{data.allowed.map((a) => <li key={a.key}><CheckCircle2 size={15} /> {a.label}</li>)}</ul>
              </SectionCard>
              <SectionCard title="Données exclues" icon={<Ban size={15} />} subtitle="Jamais transmises à l’assistant pour votre profil" className="staff-section">
                <ul className="capability-list">{data.forbidden.map((a) => <li key={a.key}><Lock size={15} color="#94a3b8" /> {a.label}</li>)}</ul>
              </SectionCard>
            </div>
            <SectionCard title="Exemples de questions prévues" icon={<Sparkles size={15} />} className="staff-section">
              <div className="chip-list" style={{ marginTop: 10 }}>{data.suggestions.map((s) => <span key={s} className="chip">{s}</span>)}</div>
              <div className="assistant-disabled" style={{ marginTop: 14 }}>
                <input className="input" disabled placeholder="Le Coach Assistant sera disponible avec le bloc IA (modèle local)." aria-label="Question (désactivé)" />
              </div>
            </SectionCard>
            <RulesNote rules={data.rules} title="Règles du futur assistant" />
          </div>
        )}
      </QueryState>
    </div>
  );
}

// ------------------------------------------------------------------ profil et parametres
export function StaffProfilePage() {
  return (
    <StaffGate module="profile">
      <ProfileContent />
    </StaffGate>
  );
}

function ProfileContent() {
  const context = useStaffContext();
  const data = context.data;
  if (!data) return null;
  const name = `${data.member.first_name} ${data.member.last_name}`;
  return (
    <div className="module-page">
      <PageHeader eyebrow="COMPTE" title="Mon profil" description="Profil, affectations et permissions définis par l’administrateur (non modifiables depuis cet espace)." />
      <section className="panel-card detail-hero">
        <Avatar name={name} size="xl" />
        <div className="detail-hero-copy">
          <div className="detail-hero-title"><h1>{name}</h1><span className="staff-profile-pill"><Shield size={13} /> {data.member.profile_label}</span></div>
          <div className="hero-facts">
            <span><Mail size={14} /> {data.member.email ?? data.user.email}</span>
            <span><Phone size={14} /> {data.member.phone ?? "—"}</span>
            <span><UserRound size={14} /> Compte : {data.user.email}</span>
          </div>
          {data.member.responsibilities && <p className="detail-hero-description">{data.member.responsibilities}</p>}
        </div>
      </section>
      <div className="staff-two-even" style={{ marginTop: 14 }}>
        <SectionCard title="Équipes affectées" icon={<Shield size={15} />} subtitle="Vous n’accédez qu’aux données de ces équipes" className="staff-section">
          {data.teams.length === 0 ? <EmptyState compact title="Aucune équipe" description="Aucune affectation active." /> : (
            <ul className="recent-list">
              {data.teams.map((t) => (
                <li key={t.id}><Avatar name={t.name} src={t.logo} size="sm" square /><div><Link to={`/staff/equipes/${t.id}`}><strong>{t.name}</strong></Link><small>{[t.category, t.season].filter(Boolean).join(" · ")}</small></div></li>
              ))}
            </ul>
          )}
        </SectionCard>
        <SectionCard title="Permissions" icon={<ShieldCheck size={15} />} subtitle="Attribuées selon votre profil ; contrôlées par le serveur à chaque requête" className="staff-section">
          <ul className="capability-list">
            {data.capabilities.map((c) => <li key={c}><CheckCircle2 size={15} /> {capabilityLabels[c] ?? c}</li>)}
          </ul>
        </SectionCard>
      </div>
      <p className="muted-note" style={{ marginTop: 12 }}><Lock size={13} /> Pour toute modification de profil, d’affectation ou de permission, contactez l’administrateur.</p>
    </div>
  );
}

export function StaffSettingsPage() {
  return (
    <StaffGate module="settings">
      <SettingsContent />
    </StaffGate>
  );
}

function SettingsContent() {
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [confirmLogout, setConfirmLogout] = useState(false);
  const logoutAll = useMutation({
    mutationFn: adminApi.logoutAll,
    onSuccess: () => {
      setAccessToken(null);
      navigate("/login", { replace: true });
    },
    onError: (error) => {
      setConfirmLogout(false);
      toast.error(apiErrorMessage(error));
    },
  });
  if (!user) return null;
  return (
    <div className="module-page">
      <PageHeader eyebrow="COMPTE" title="Paramètres" description="Sécurité de votre compte et sessions actives." />
      <div className="settings-grid">
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><UserRound size={17} /> Compte</h3><p>Rôle <RoleBadge role={user.role} /></p></div></div>
          <dl className="locked-grid">
            <div className="locked-row"><dt>Adresse e-mail</dt><dd>{user.email}</dd></div>
            <div className="locked-row"><dt>Dernière connexion</dt><dd>{user.last_login_at ? formatDateTime(user.last_login_at) : "—"}</dd></div>
            <div className="locked-row"><dt>Compte créé le</dt><dd>{formatDateTime(user.created_at)}</dd></div>
          </dl>
          <p className="muted-note">Profil, affectations et permissions sont gérés par l’administrateur (<Link to="/staff/profil">voir mon profil</Link>).</p>
        </section>
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><KeyRound size={17} /> Mot de passe</h3><p>10 caractères minimum, lettres et chiffres. Le changement ferme vos autres sessions.</p></div></div>
          <PasswordForm onDone={() => toast.success("Mot de passe modifié. Les autres sessions ont été fermées.")} />
        </section>
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><ShieldCheck size={17} /> Confidentialité</h3><p>Les données des joueurs consultées dans cet espace sont limitées à vos équipes et à votre profil. Les accès aux données médicales sont tracés.</p></div></div>
          <div className="panel-heading"><div><h3><LogOut size={17} /> Sessions</h3><p>Déconnecte tous vos appareils, y compris celui-ci.</p></div></div>
          <button type="button" className="btn btn-danger" onClick={() => setConfirmLogout(true)}><LogOut size={16} /> Se déconnecter de tous les appareils</button>
        </section>
      </div>
      <ConfirmDialog
        open={confirmLogout}
        title="Fermer toutes les sessions ?"
        message="Vous serez déconnecté de tous vos appareils, y compris celui-ci."
        confirmLabel="Tout déconnecter"
        pending={logoutAll.isPending}
        onClose={() => setConfirmLogout(false)}
        onConfirm={() => logoutAll.mutate()}
      />
    </div>
  );
}
