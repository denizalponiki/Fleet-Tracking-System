import { useId, useState, type MouseEvent } from 'react';
import { Link, useLocation } from 'react-router-dom';
import type { Role } from '../api/client';
import { Icon } from '../components/Icon';
import { Logo } from '../components/Logo';
import { navGroups, ROLE_LABEL, type NavGroup } from '../navigation/nav';

const ROW = 'flex items-center gap-3 rounded-lg py-2.5 pr-3';
const ACTIVE = 'bg-primary font-semibold text-white';
const IDLE = 'text-tint-100 hover:bg-[#0A4F8A]';

const isInside = ({ item, children }: NavGroup, path: string) => item.to === path || children.some((child) => child.to === path);

function Group({ group, path, open, onToggle, badge }: { group: NavGroup; path: string; open: boolean; onToggle: () => void; badge?: number }) {
  const listId = useId();
  const { item, children } = group;
  const hasChildren = children.length > 0;
  // "Reports" opens the same page as its first sub item; while the list is open only the sub item is marked.
  const sharesPage = children.some((child) => child.to === item.to);
  const inside = isInside(group, path);
  const active = open && hasChildren ? item.to === path && !sharesPage : inside;

  /** The first press goes to the page, and that opens its list; a press on the current page only opens or closes the list. */
  function press(event: MouseEvent) {
    if (hasChildren && (item.to === path || (sharesPage && inside))) {
      event.preventDefault();
      onToggle();
    }
  }

  return (
    <li>
      <div className={`flex items-center rounded-lg ${active ? ACTIVE : IDLE}`}>
        <Link to={item.to} onClick={press} aria-current={active && item.to === path ? 'page' : undefined} className={`${ROW} min-w-0 flex-1 pl-3 text-[15px] ${active ? '' : 'font-medium'}`}>
          {item.icon && <Icon name={item.icon} />}
          {item.label}
          {badge ? (
            <span className="ml-auto rounded-full bg-red-600 px-2 py-0.5 text-xs font-bold text-white">
              {badge}
              <span className="sr-only"> open</span>
            </span>
          ) : null}
        </Link>
        {hasChildren && (
          <button type="button" aria-expanded={open} aria-controls={listId} aria-label={`${item.label} submenu`} onClick={onToggle} className="rounded-lg p-2.5 hover:text-white">
            <Icon name="chevron-down" size={18} className={`transition-transform motion-reduce:transition-none ${open ? 'rotate-180' : ''}`} />
          </button>
        )}
      </div>
      {hasChildren && (
        <ul id={listId} hidden={!open} className="mt-1 space-y-1">
          {children.map((child) => (
            <li key={child.to}>
              <Link to={child.to} aria-current={child.to === path ? 'page' : undefined} className={`${ROW} pl-11 text-sm ${child.to === path ? ACTIVE : IDLE}`}>
                {child.label}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

/** `badges` puts a count next to an item, keyed by its path (e.g. open alerts). */
export function Sidebar({ role, onSignOut, badges }: { role: Role; onSignOut: () => void; badges?: Record<string, number> }) {
  const { pathname } = useLocation();
  const groups = navGroups(role);
  const groupOf = (path: string) => groups.find((g) => isInside(g, path))?.item.label ?? null;

  // One list is open at a time: the one of the current page, until the user opens or closes another.
  const [open, setOpen] = useState<string | null>(() => groupOf(pathname));
  const [shownPath, setShownPath] = useState(pathname);
  if (shownPath !== pathname) {
    setShownPath(pathname);
    setOpen(groupOf(pathname));
  }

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
      <nav aria-label="Main" className="mt-3 flex-1">
        <ul className="flex flex-col gap-1">
          {groups.map((group) => {
            const { label, to } = group.item;
            return (
              <Group key={label} group={group} path={pathname} open={open === label} onToggle={() => setOpen(open === label ? null : label)} badge={badges?.[to]} />
            );
          })}
        </ul>
      </nav>
      <button type="button" onClick={onSignOut} className="mt-2 flex items-center gap-3 border-t border-[#0A4F8A] px-3 pt-3 text-left text-[15px] font-medium hover:text-white">
        <Icon name="logout" />
        Log out
      </button>
    </aside>
  );
}
