import { ChevronLeft, ChevronRight, ShieldCheck, X } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { SIDEBAR_NAV_GROUPS } from '@/constants/navigation';
import { useWorkspace } from '@/hooks/useWorkspace';
import { cn } from '@/utils/cn';

function SidebarContent({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const { toggleSidebarCollapsed } = useWorkspace();

  return (
    <div className="flex h-full flex-col bg-sidebar text-slate-200 select-none">
      {/* Brand header */}
      <div className="flex h-[68px] shrink-0 items-center justify-between border-b border-white/10 px-4">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          {!collapsed ? (
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-white">ESG Intelligence AI</p>
              <p className="truncate text-[10px] font-medium uppercase tracking-wider text-slate-400">
                Enterprise Workspace
              </p>
            </div>
          ) : null}
        </div>

        <button
          type="button"
          onClick={toggleSidebarCollapsed}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="hidden lg:inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-slate-400 hover:bg-sidebar-hover hover:text-white"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      {/* Navigation groups */}
      <nav aria-label="Primary Sidebar Navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {SIDEBAR_NAV_GROUPS.map((group) => (
          <div key={group.id}>
            {!collapsed ? (
              <p className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                {group.label}
              </p>
            ) : null}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <li key={item.id}>
                    <NavLink
                      to={item.path}
                      end={item.path === '/'}
                      onClick={onNavigate}
                      title={collapsed ? item.label : undefined}
                      className={({ isActive }) =>
                        cn(
                          'group flex items-center gap-3 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors',
                          isActive
                            ? 'bg-primary text-white shadow-sm'
                            : 'text-slate-300 hover:bg-sidebar-hover hover:text-white',
                          collapsed ? 'justify-center' : undefined
                        )
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      {!collapsed ? <span className="truncate">{item.label}</span> : null}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      {/* Footer status */}
      <div className="shrink-0 border-t border-white/10 p-3">
        {!collapsed ? (
          <div className="rounded-lg bg-sidebar-hover/80 px-3 py-2">
            <p className="text-xs font-medium text-white">Local Command Center</p>
            <p className="text-[11px] text-slate-400">MySQL 8 · Local ChromaDB</p>
          </div>
        ) : (
          <div className="flex justify-center" title="Local Workspace">
            <span className="h-2.5 w-2.5 rounded-full bg-success" />
          </div>
        )}
      </div>
    </div>
  );
}

export function AppSidebar() {
  const { sidebarCollapsed, mobileSidebarOpen, setMobileSidebarOpen } = useWorkspace();

  return (
    <>
      {/* Desktop fixed collapsible sidebar */}
      <aside
        aria-label="Desktop Sidebar"
        className={cn(
          'hidden lg:block shrink-0 border-r border-slate-800 transition-all duration-200',
          sidebarCollapsed ? 'w-[72px]' : 'w-[250px]'
        )}
      >
        <div className="sticky top-0 h-screen">
          <SidebarContent collapsed={sidebarCollapsed} />
        </div>
      </aside>

      {/* Mobile drawer */}
      {mobileSidebarOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/60"
            onClick={() => setMobileSidebarOpen(false)}
          />
          <aside className="relative z-10 flex w-[250px] flex-col bg-sidebar shadow-xl">
            <button
              type="button"
              aria-label="Close navigation menu"
              onClick={() => setMobileSidebarOpen(false)}
              className="absolute right-3 top-4 rounded-md p-1 text-slate-400 hover:bg-sidebar-hover hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
            <SidebarContent
              collapsed={false}
              onNavigate={() => setMobileSidebarOpen(false)}
            />
          </aside>
        </div>
      ) : null}
    </>
  );
}
