import { Component, ErrorInfo, ReactNode } from "react";

type ErrorBoundaryProps = {
  children: ReactNode;
};

type ErrorBoundaryState = {
  hasError: boolean;
  errorId: string;
};

export default class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, errorId: "" };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true, errorId: crypto.randomUUID() };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    const errorId = this.state.errorId || crypto.randomUUID();
    console.error("UniGuru frontend error", {
      errorId,
      error,
      componentStack: errorInfo.componentStack,
    });
    window.dispatchEvent(
      new CustomEvent("uniguru:frontend-error", {
        detail: {
          errorId,
          message: error.message,
          componentStack: errorInfo.componentStack,
        },
      })
    );
  }

  handleReload = () => {
    window.location.reload();
  };

  render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    return (
      <main
        role="alert"
        className="flex min-h-screen items-center justify-center bg-canvas px-6 text-ink transition-colors duration-200"
      >
        <section className="w-full max-w-md rounded-xl border border-line-subtle bg-surface p-8 text-center shadow-saas-md">
          <div className="mx-auto mb-4 flex h-11 w-11 items-center justify-center rounded-lg bg-status-danger-soft text-status-danger text-base font-semibold">
            !
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-ink">
            UniGuru needs a fresh start
          </h1>
          <p className="mt-2 text-sm text-ink-secondary leading-relaxed">
            Something unexpected interrupted this page. Your session data was not lost.
          </p>
          <button
            type="button"
            onClick={this.handleReload}
            className="mt-6 inline-flex items-center justify-center rounded-xl aurora-btn px-5 py-2.5 text-sm font-medium text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            Reload UniGuru
          </button>
        </section>
      </main>
    );
  }
}
