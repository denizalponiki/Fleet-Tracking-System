import { Link, Outlet } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { OpenAlertsProvider } from '../maintenance/OpenAlertsProvider';
import { useOpenAlerts } from '../maintenance/openAlerts';
import { canAccess, ROLE_LABEL } from '../navigation/nav';
import type { Role } from '../api/client';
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
  const text = count === 1 ? '1 open alert' : `${count} open alerts`;
  const className = `flex items-center gap-2 rounded-full px-3 py-1.5 text-[13px] font-medium ${
    count > 0 ? 'bg-red-50 text-red-700' : 'bg-tint-100 text-navy'
  }`;
  const body = (
    <>
      Open alerts
      <span aria-hidden="true" className={`rounded-full px-2 py-0.5 text-xs font-bold ${count > 0 ? 'bg-red-600 text-white' : 'bg-white text-navy'}`}>
        {count}
      </span>
      <span className="sr-only">: {text}</span>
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

/** Layout of every signed-in page: role sidebar, top bar with the user, page content. */
export function AppShell() {
  const { user, signOut } = useAuth();
  if (!user) return null;
  return (
    <OpenAlertsProvider role={user.role}>
      <div className="flex min-h-screen">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-navy focus:shadow-card">
          Skip to content
        </a>
        <SidebarWithBadge role={user.role} onSignOut={() => signOut()} />
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-16 items-center justify-end gap-3 bg-white px-8 shadow-sm">
            <AlertIndicator role={user.role} />
            <div className="text-right">
              <p className="text-sm font-semibold">{user.fullName}</p>
              <p className="text-[11px] font-medium text-slate-500">{ROLE_LABEL[user.role]}</p>
            </div>
            <span aria-hidden="true" className="flex h-9 w-9 items-center justify-center rounded-full bg-primary text-[13px] font-bold text-white">
              {initials(user.fullName)}
            </span>
          </header>
          <main id="main" tabIndex={-1} className="flex flex-1 flex-col gap-6 p-8 outline-none">
            <div className="mx-auto flex w-full max-w-[1200px] flex-col gap-6">
              <Outlet />
            </div>
          </main>
        </div>
      </div>
    </OpenAlertsProvider>
  );
}
