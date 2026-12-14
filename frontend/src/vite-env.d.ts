/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "true" shows a role picker on the login page; only with the Prism mock in development. */
  readonly VITE_MOCK_ROLE_PICKER?: string;
}
