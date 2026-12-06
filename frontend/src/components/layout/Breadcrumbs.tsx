import { ChevronRight, Home } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { NAV_ITEMS, SIDEBAR_NAV_GROUPS } from '@/constants/navigation';

export function Breadcrumbs() {
  const { pathname } = useLocation();
  const activeItem =
    NAV_ITEMS.find((item) => item.path === pathname) ??
    NAV_ITEMS.find((item) => pathname !== '/' && item.path !== '/' && pathname.startsWith(item.path));

  const activeGroup = activeItem
    ? SIDEBAR_NAV_GROUPS.find((g) => g.id === activeItem.group)
    : undefined;

  return (
    <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-text-secondary">
      <Link
        to="/"
        className="inline-flex items-center gap-1 rounded px-1 py-0.5 hover:bg-workspace hover:text-text-main"
      >
        <Home className="h-3.5 w-3.5" />
        <span className="hidden sm:inline">Workspace</span>
      </Link>
      {activeGroup ? (
        <>
          <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
          <span className="hidden md:inline font-medium text-text-secondary">
            {activeGroup.label}
          </span>
        </>
      ) : null}
      {activeItem ? (
        <>
          <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
          <span className="font-semibold text-text-main">{activeItem.label}</span>
        </>
      ) : null}
    </nav>
  );
}
