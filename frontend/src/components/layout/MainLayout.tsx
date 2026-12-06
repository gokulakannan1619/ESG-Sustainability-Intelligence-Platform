import { Outlet } from 'react-router-dom';
import { useWorkspace } from '@/hooks/useWorkspace';
import { cn } from '@/utils/cn';
import { AppSidebar } from './AppSidebar';
import { TopNavbar } from './TopNavbar';

export function MainLayout() {
  const { themeMode } = useWorkspace();

  return (
    <div
      className={cn(
        'flex min-h-screen text-text-main',
        themeMode === 'slate' ? 'bg-slate-100' : 'bg-workspace'
      )}
    >
      <AppSidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopNavbar />
        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-[1440px]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
