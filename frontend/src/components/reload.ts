import { createContext } from 'react';

/** Loads the current page again; set by AppShell. A browser reload would sign the user out (ADR-005). */
export const ReloadContext = createContext<(() => void) | null>(null);
