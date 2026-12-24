import { Component, type ReactNode } from 'react';
import { LoadError } from '../components/LoadError';

/** Keeps the menu usable when a page crashes, instead of a white screen. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) return <LoadError title="This page could not be shown" detail="Something went wrong on this page. The rest of the application still works." />;
    return this.props.children;
  }
}
