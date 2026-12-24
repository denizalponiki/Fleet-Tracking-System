import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { Icon } from '../components/Icon';
import { ReloadContext } from '../components/reload';
import { OpenAlertsProvider } from '../maintenance/OpenAlertsProvider';
import { useOpenAlerts } from '../maintenance/openAlerts';
import { canAccess, ROLE_LABEL } from '../navigation/nav';
import type { Role } from '../api/client';
import { ErrorBoundary } from './ErrorBoundary';
import { Sidebar } from './Sidebar';

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join('');
}

const ALERTS_PATH = '/maintenance/alerts';

/** US-43 AC1: the open-alert indicator in the top bar (maintenance officer and fleet manager). */
function AlertIndicator({ role }: { role: Role }) {
  const { count } = useOpenAlerts();
  if (count === null) return null;
  // Starts with the visible words, so speech control finds it (WCAG 2.5.3).
  const text = `Open alerts ${count}`;
  const className = `flex items-center gap-2 rounded-full px-3 py-1.5 text-[13px] font-medium ${
    count > 0 ? 'bg-red-50 text-red-700' : 'bg-tint-100 text-navy'
  }`;
  const body = (
    <>
      Open alerts{' '}
      <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${count > 0 ? 'bg-red-600 text-white' : 'bg-white text-navy'}`}>
        {count}
      </span>
    </>
  );
  return canAccess(role, ALERTS_PATH) ? (
    <Link to={ALERTS_PATH} className={className} aria-label={text}>
      {body}
    </Link>
  ) : (
    <span role="status" className={className} aria-label={text}>
      {body}
    </span>
  );
}

function SidebarWithBadge({ role, onSignOut }: { role: Role; onSignOut: () => void }) {
  const { count } = useOpenAlerts();
  return <Sidebar role={role} onSignOut={onSignOut} badges={count ? { [ALERTS_PATH]: count } : undefined} />;
}

/** The same sidebar as a drawer on screens below 1024 px (NFR-USE-01: usable at 360 px). */
function MobileMenu({ role, onSignOut }: { role: Role; onSignOut: () => void }) {
  const [open, setOpen] = useState(false);
  const { key } = useLocation();
  const opener = useRef<HTMLButtonElement>(null);
  const drawer = useRef<HTMLDivElement>(null);

  // Following a link closes the menu, also the link of the current page.
  const [shownKey, setShownKey] = useState(key);
  if (shownKey !== key) {
    setShownKey(key);
    setOpen(false);
  }

  useEffect(() => {
    if (open) drawer.current?.querySelector<HTMLElement>('nav a')?.focus();
  }, [open]);

  function close() {
    setOpen(false);
    opener.current?.focus();
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === 'Escape') close();
    if (event.key !== 'Tab') return;
    // Keep the keyboard inside the menu while it covers the page.
    const items = [...drawer.current!.querySelectorAll<HTMLElement>('a, button')].filter((e) => !e.closest('[hidden]'));
    const [first, last] = [items[0]!, items[items.length - 1]!];
    if (event.shiftKey ? document.activeElement === first : document.activeElement === last) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  }

  return (
    <div className="mr-auto lg:hidden">
      <button ref={opener} type="button" aria-expanded={open} onClick={() => setOpen(true)} className="flex items-center gap-2 rounded-lg p-2 text-sm font-semibold text-navy hover:bg-tint-100">
        <Icon name="menu" />
        Menu
      </button>
      {open && (
        <div ref={drawer} role="dialog" aria-modal="true" aria-label="Menu" onKeyDown={onKeyDown} className="fixed inset-0 z-40 flex">
          <div className="relative z-10 h-full overflow-y-auto">
            <SidebarWithBadge role={role} onSignOut={onSignOut} />
          </div>
          <button type="button" aria-label="Close menu" onClick={close} className="absolute inset-0 bg-slate-900/50" />
        </div>
      )}
    </div>
  );
}

/** Layout of every signed-in page: role sidebar, top bar with the user, page content. */
export function AppShell() {
  const { user, signOut } = useAuth();
  // Changing the key loads the page again without losing the session.
  const [attempt, setAttempt] = useState(0);
  const { pathname } = useLocation();
  if (!user) return null;
  return (
    <OpenAlertsProvider role={user.role}>
      <div className="flex min-h-screen">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-navy focus:shadow-card">
          Skip to content
        </a>
        <div className="hidden lg:flex">
          <SidebarWithBadge role={user.role} onSignOut={() => signOut()} />
        </div>
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-16 items-center justify-end gap-3 bg-white px-4 shadow-sm sm:px-8">
            <MobileMenu role={user.role} onSignOut={() => signOut()} />
            <AlertIndicator role={user.role} />
            <div className="hidden min-w-0 text-right sm:block">
              <p className="max-w-[280px] truncate text-sm font-semibold">{user.fullName}</p>
              <p className="text-[11px] font-medium text-slate-500">{ROLE_LABEL[user.role]}</p>
            </div>
            <span aria-hidden="true" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary text-[13px] font-bold text-white">
              {initials(user.fullName)}
            </span>
          </header>
          <main id="main" tabIndex={-1} className="flex flex-1 flex-col gap-6 p-4 outline-none sm:p-8">
            <div className="mx-auto flex w-full max-w-[1200px] flex-col gap-6">
              <ReloadContext.Provider value={() => setAttempt((n) => n + 1)}>
                <ErrorBoundary key={`${pathname}#${attempt}`}>
                  <Outlet />
                </ErrorBoundary>
              </ReloadContext.Provider>
            </div>
          </main>
        </div>
      </div>
    </OpenAlertsProvider>
  );
}
