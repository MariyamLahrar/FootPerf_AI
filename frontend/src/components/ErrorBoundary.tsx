import { Component, type ErrorInfo, type ReactNode } from "react";

interface State {
  error: Error | null;
}

/** Isole une erreur d'affichage dans la page courante au lieu de vider toute l'application. */
export class PageErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Erreur d'affichage", error, info.componentStack);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="error-card" role="alert">
          <strong>Cette page n’a pas pu s’afficher.</strong>
          <span>Une erreur inattendue est survenue. Rechargez la page ou revenez au tableau de bord.</span>
          <button type="button" className="text-button" onClick={() => this.setState({ error: null })}>Réessayer</button>
        </div>
      );
    }
    return this.props.children;
  }
}
