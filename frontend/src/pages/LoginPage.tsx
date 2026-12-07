import { useState, type FormEvent } from "react";
import { Activity, ArrowRight, Eye, EyeOff, LockKeyhole, Mail, ShieldCheck } from "lucide-react";
import { useMutation } from "@tanstack/react-query";
import axios from "axios";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import type { ApiErrorResponse, UserRole } from "../types";

function homeForRole(role: UserRole): string {
  return `/${role}`;
}

export function LoginPage() {
  const { signIn, isAuthenticated, user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const signInMutation = useMutation({
    mutationFn: () => signIn(email.trim(), password),
    onSuccess: (user) => {
      const requestedPath = (location.state as { from?: string } | null)?.from;
      navigate(requestedPath?.startsWith(`/${user.role}`) ? requestedPath : homeForRole(user.role), {
        replace: true,
      });
    },
  });

  if (isAuthenticated && user) return <Navigate to={homeForRole(user.role)} replace />;

  const errorResponse = axios.isAxiosError<ApiErrorResponse>(signInMutation.error)
    ? signInMutation.error.response?.data?.error?.message
    : undefined;
  const errorMessage = errorResponse ??
    (signInMutation.isError
      ? "Connexion impossible. Vérifiez vos identifiants et que l’API est disponible."
      : undefined);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    signInMutation.mutate();
  }

  return (
    <main className="login-page">
      <section className="login-visual">
        <div className="login-visual-grid" />
        <div className="login-visual-top">
          <div className="login-brand">
            <span className="login-brand-mark"><Activity size={22} strokeWidth={2.6} /></span>
            <span>FootPerf <b>AI</b></span>
          </div>
          <span className="login-platform-tag"><i /> PERFORMANCE PLATFORM</span>
        </div>
        <div className="login-visual-content">
          <span className="eyebrow"><span /> L’INTELLIGENCE AU SERVICE DU JEU</span>
          <h1>La performance<br />se <span>construit</span><br />ensemble.</h1>
          <p>
            Une vision claire de chaque performance. Des données utiles pour faire
            progresser chaque joueur et toute l’équipe.
          </p>
          <div className="login-feature-list">
            <div><ShieldCheck size={17} /><span>Accès sécurisé par rôle</span></div>
            <div><Activity size={17} /><span>Analyse centrée sur le joueur</span></div>
          </div>
        </div>
        <div className="login-visual-footer">
          <span>EMSI RABAT <i>·</i> FOOTPERF AI</span>
          <span>© 2026</span>
        </div>
        <div className="pitch-art" aria-hidden="true">
          <div className="pitch-circle" />
          <div className="pitch-line pitch-line-one" />
          <div className="pitch-line pitch-line-two" />
          <div className="pitch-dot" />
        </div>
      </section>

      <section className="login-panel">
        <div className="login-panel-top">
          <span className="mobile-login-brand"><Activity size={20} /> FootPerf <b>AI</b></span>
          <span className="secure-label"><LockKeyhole size={14} /> Connexion sécurisée</span>
        </div>
        <div className="login-form-wrap">
          <div className="login-heading">
            <span className="login-heading-icon"><Activity size={21} /></span>
            <p className="login-kicker">BON RETOUR</p>
            <h2>Connectez-vous</h2>
            <p className="login-subtitle">Accédez à votre espace de performance.</p>
          </div>

          <form onSubmit={submit} className="login-form">
            <label htmlFor="email">Adresse e-mail</label>
            <div className="input-wrap">
              <Mail size={18} />
              <input
                id="email"
                type="email"
                autoComplete="username"
                placeholder="nom@club.ma"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />
            </div>

            <div className="password-label-row">
              <label htmlFor="password">Mot de passe</label>
            </div>
            <div className="input-wrap">
              <LockKeyhole size={18} />
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                placeholder="Saisissez votre mot de passe"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
              <button
                type="button"
                className="password-toggle"
                aria-label={showPassword ? "Masquer le mot de passe" : "Afficher le mot de passe"}
                onClick={() => setShowPassword((value) => !value)}
              >
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>

            {errorMessage && (
              <div className="form-error" role="alert">
                {errorMessage}
              </div>
            )}

            <button className="login-submit" type="submit" disabled={signInMutation.isPending}>
              {signInMutation.isPending ? (
                <><span className="button-spinner" /> Connexion en cours…</>
              ) : (
                <>Se connecter <ArrowRight size={17} /></>
              )}
            </button>
          </form>

          <div className="login-notice">
            <ShieldCheck size={17} />
            <span>Votre espace et vos données sont protégés par votre rôle d’accès.</span>
          </div>
        </div>
        <footer className="login-panel-footer">
          <span>Besoin d’aide ? Contactez votre administrateur.</span>
          <span>FootPerf AI <i>·</i> 2026</span>
        </footer>
      </section>
    </main>
  );
}
