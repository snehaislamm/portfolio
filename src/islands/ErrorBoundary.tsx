/**
 * Island error boundary (Story 2.5): a JS error inside an island renders nothing instead of breaking the
 * page. Every island wraps its content in it, so the pre-rendered page (Glance Card Résumé, the content)
 * always keeps working. `onError` (optional) lets an island fall back to a safe state when it fails.
 */
import { Component, type ReactNode } from 'react';

interface Props {
  children?: ReactNode;
  onError?: (error: unknown) => void;
}

interface State {
  failed: boolean;
}

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidCatch(error: unknown): void {
    try {
      this.props.onError?.(error);
    } catch {
      // A failing fallback must not break the page either.
    }
  }

  render(): ReactNode {
    return this.state.failed ? null : this.props.children;
  }
}
