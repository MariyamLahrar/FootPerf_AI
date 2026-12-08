import type { ReactNode } from "react";
import { apiErrorMessage } from "../../lib/api";

interface QueryStateProps {
  isLoading: boolean;
  error: unknown;
  onRetry?: () => void;
  label?: string;
  children: ReactNode;
}

/** Affiche un indicateur de chargement ou une erreur avant le contenu. */
export function QueryState({ isLoading, error, onRetry, label = "Chargement", children }: QueryStateProps) {
  if (isLoading) {
    return (
      <div className="inline-loader" role="status">
        <span className="loading-spinner" /> {label}…
      </div>
    );
  }
  if (error) {
    return (
      <div className="error-card" role="alert">
        <strong>Impossible de charger ces données.</strong>
        <span>{apiErrorMessage(error)}</span>
        {onRetry && (
          <button type="button" className="text-button" onClick={onRetry}>
            Réessayer
          </button>
        )}
      </div>
    );
  }
  return <>{children}</>;
}
