import { NavLink } from 'react-router-dom';
import type { Role } from '../api/client';
import { Icon } from '../components/Icon';
import { Logo } from '../components/Logo';
import { NAV_BY_ROLE, ROLE_LABEL, type NavItem } from '../navigation/nav';

/** "Reports" opens the same page as its first sub item; only the sub item is then marked as the current page. */
function isGroup(items: NavItem[], item: NavItem): boolean {
  return !item.sub && items.some((other) => other.sub && other.to === item.to);
}

/** `badges` puts a count next to an item, keyed by its path (e.g. open alerts). */
export function Sidebar({ role, onSignOut, badges }: { role: Role; onSignOut: () => void; badges?: Record<string, number> }) {
  return (
    <aside className="flex w-[260px] shrink-0 flex-col gap-1 bg-navy px-4 py-5 text-tint-100">
      <div className="flex items-center gap-2.5">
        <Logo size={38} tone="dark" />
        <div>
          <p className="text-2xl font-extrabold leading-none tracking-wide text-white">FTS</p>
          <p className="text-xs font-medium text-tint-300">Fleet Tracking System</p>
        </div>
      </div>
      <p className="mt-3 rounded-lg bg-[#0A4F8A] px-3 py-2 text-xs font-semibold text-tint-200">Role: {ROLE_LABEL[role]}</p>
      <nav aria-label="Main" className="mt-3 flex flex-1 flex-col gap-1">
        {NAV_BY_ROLE[role].map((item) => (
          <NavLink
            key={`${item.label}-${item.to}`}
            to={item.to}
            end
            aria-current={isGroup(NAV_BY_ROLE[role], item) ? false : 'page'}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg py-2.5 pr-3 text-[15px] ${item.sub ? 'pl-11 text-sm' : 'pl-3 font-medium'} ${
                isActive && !isGroup(NAV_BY_ROLE[role], item) ? 'bg-primary font-semibold text-white' : 'text-tint-100 hover:bg-[#0A4F8A]'
              }`
            }
          >
            {item.icon && <Icon name={item.icon} />}
            {item.label}
            {badges?.[item.to] ? (
              <span className="ml-auto rounded-full bg-red-600 px-2 py-0.5 text-xs font-bold text-white">
                {badges[item.to]}
                <span className="sr-only"> open</span>
              </span>
            ) : null}
          </NavLink>
        ))}
      </nav>
      <button type="button" onClick={onSignOut} className="mt-2 flex items-center gap-3 border-t border-[#0A4F8A] px-3 pt-3 text-left text-[15px] font-medium hover:text-white">
        <Icon name="logout" />
        Log out
      </button>
    </aside>
  );
}
