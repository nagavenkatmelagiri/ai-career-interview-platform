import { Component, type ReactNode } from "react";
import { Alert } from "./ui";

/** Shows a message instead of a blank page if a component crashes. React needs a class for this. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (!this.state.hasError) return this.props.children;
    return (
      <Alert tone="error">
        <p>This page could not be shown.</p>
        <button type="button" onClick={() => window.location.reload()} className="min-h-11 font-semibold underline underline-offset-3">
          Reload the page
        </button>
      </Alert>
    );
  }
}
