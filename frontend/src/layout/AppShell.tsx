import { Outlet } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { Sidebar } from './Sidebar';

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join('');
}

/** Layout of every signed-in page: role sidebar, top bar with the user, page content. */
export function AppShell() {
  const { user, signOut } = useAuth();
  if (!user) return null;
  return (
    <div className="flex min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-navy focus:shadow-card">
        Skip to content
      </a>
      <Sidebar role={user.role} onSignOut={() => signOut()} />
      <div className="flex flex-1 flex-col">
        <header className="flex h-16 items-center justify-end gap-3 bg-white px-8 shadow-sm">
          <div className="text-right">
            <p className="text-sm font-semibold">{user.fullName}</p>
            <p className="text-[11px] font-medium text-slate-500">{user.role}</p>
          </div>
          <span aria-hidden="true" className="flex h-9 w-9 items-center justify-center rounded-full bg-primary text-[13px] font-bold text-white">
            {initials(user.fullName)}
          </span>
        </header>
        <main id="main" tabIndex={-1} className="flex flex-1 flex-col gap-6 p-8 outline-none">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
