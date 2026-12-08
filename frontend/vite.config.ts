/// <reference types="vitest" />
import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// The browser always calls /api/v1 (same origin as in production behind Nginx, see docs/c4/README.md).
// In development Vite forwards these calls either to the Prism mock (default) or to a running backend.
// Tests format dates in the team's time zone so the expected strings are the same on every machine.
process.env.TZ ??= 'Europe/Istanbul';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const target = env.API_PROXY_TARGET || 'http://localhost:4010';
  // Prism serves the operations without the /api/v1 prefix; the backend serves them under it.
  const stripPrefix = (env.API_PROXY_STRIP_PREFIX ?? 'true') === 'true';

  return {
    plugins: [react()],
    define: {
      // Role picker on the login page: only on the dev server, and by default only when talking to the Prism mock.
      'import.meta.env.VITE_MOCK_ROLE_PICKER': JSON.stringify(
        mode === 'development' ? (env.VITE_MOCK_ROLE_PICKER ?? String(stripPrefix)) : 'false',
      ),
    },
    server: {
      port: 5173,
      proxy: {
        '/api/v1': {
          target,
          changeOrigin: true,
          rewrite: stripPrefix ? (path) => path.replace(/^\/api\/v1/, '') : undefined,
        },
      },
    },
    test: {
      globals: true,
      environment: 'jsdom',
      setupFiles: ['./src/test/setup.ts'],
      css: false,
      coverage: {
        provider: 'v8',
        reporter: ['text', 'html', 'lcov'],
        include: ['src/**/*.{ts,tsx}'],
        exclude: ['src/api/schema.d.ts', 'src/main.tsx', 'src/vite-env.d.ts', 'src/**/*.test.{ts,tsx}', 'src/test/**'],
        // Sprint 3 requires at least 50 % unit-test coverage (US-49); CI fails below it.
        thresholds: { lines: 50, statements: 50, functions: 50, branches: 50 },
      },
    },
  };
});
