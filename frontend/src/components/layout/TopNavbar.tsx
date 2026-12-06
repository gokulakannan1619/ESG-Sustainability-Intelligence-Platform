import { useState } from 'react';
import {
  Activity,
  Bell,
  Building2,
  Calendar,
  LogOut,
  Menu,
  Monitor,
  Sun,
  UserCircle2,
} from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { StatusBadge } from '@/components/common/StatusBadge';
import { SearchInput } from '@/components/common/SearchInput';
import { REPORTING_YEARS } from '@/constants/navigation';
import { useWorkspace } from '@/hooks/useWorkspace';
import { useAuth } from '@/hooks/useAuth';
import { Breadcrumbs } from './Breadcrumbs';
import { useToast } from '@/hooks/useToast';

const WORKFLOW_BADGE_LABELS = {
  idle: { label: 'Workflows: Idle', tone: 'neutral' as const },
  running: { label: 'Workflows: Running', tone: 'info' as const },
  attention: { label: 'Review Required', tone: 'warning' as const },
  error: { label: 'Workflow Alert', tone: 'danger' as const },
};

export function TopNavbar() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { isAuthenticated, logout } = useAuth();
  const { notify } = useToast();
  const {
    companies,
    companiesLoading,
    companiesError,
    refreshCompanies,
    selectedCompanyId,
    setSelectedCompanyId,
    reportingYear,
    setReportingYear,
    globalSearch,
    setGlobalSearch,
    themeMode,
    setThemeMode,
    workflowStatus,
    setMobileSidebarOpen,
  } = useWorkspace();

  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const badgeMeta = WORKFLOW_BADGE_LABELS[workflowStatus];

  const signOut = async () => {
    try {
      await logout();
      queryClient.clear();
      navigate('/login', { replace: true });
    } catch (error) {
      notify({
        type: 'error',
        title: 'Sign out failed',
        description: error instanceof Error ? error.message : 'Unable to end this session.',
      });
    }
  };

  return (
    <header className="sticky top-0 z-30 flex h-[68px] shrink-0 items-center justify-between gap-3 border-b border-border bg-card px-4 lg:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          aria-label="Open navigation menu"
          onClick={() => setMobileSidebarOpen(true)}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border text-text-secondary hover:bg-workspace hover:text-text-main lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
        <Breadcrumbs />
      </div>

      <div className="flex items-center gap-2.5">
        {/* Global search */}
        <SearchInput
          value={globalSearch}
          onChange={setGlobalSearch}
          placeholder="Search metrics, docs, questions..."
          ariaLabel="Global workspace search"
          className="hidden xl:flex w-64"
        />

        {/* Company selector */}
        <div className="hidden md:flex items-center gap-1.5 rounded-lg border border-border bg-workspace/50 px-2.5 h-9">
          <Building2 className="h-3.5 w-3.5 text-text-secondary shrink-0" />
          <select
            aria-label="Select company"
            value={selectedCompanyId}
            onChange={(e) => setSelectedCompanyId(e.target.value)}
            disabled={companiesLoading || companies.length === 0}
            className="bg-transparent text-xs font-medium text-text-main focus:outline-none max-w-[200px]"
          >
            {companies.length === 0 ? (
              <option value="">
                {companiesLoading
                  ? 'Loading companies...'
                  : companiesError
                    ? 'Companies unavailable'
                    : 'No companies found'}
              </option>
            ) : null}
            {companies.map((company) => (
              <option key={company.id} value={company.id}>
                {company.name}
              </option>
            ))}
          </select>
          {companiesError ? (
            <button
              type="button"
              onClick={refreshCompanies}
              className="text-xs font-medium text-primary hover:underline"
            >
              Retry
            </button>
          ) : null}
        </div>

        {/* Reporting year selector */}
        <div className="flex items-center gap-1.5 rounded-lg border border-border bg-workspace/50 px-2.5 h-9">
          <Calendar className="h-3.5 w-3.5 text-text-secondary shrink-0" />
          <select
            aria-label="Select reporting year"
            value={reportingYear}
            onChange={(e) => setReportingYear(Number(e.target.value))}
            className="bg-transparent text-xs font-medium text-text-main focus:outline-none"
          >
            {REPORTING_YEARS.map((year) => (
              <option key={year} value={year}>
                FY {year}
              </option>
            ))}
          </select>
        </div>

        {/* Workflow status */}
        <div className="hidden sm:flex items-center gap-1.5">
          <Activity className="h-3.5 w-3.5 text-text-secondary hidden lg:block" />
          <StatusBadge label={badgeMeta.label} tone={badgeMeta.tone} />
        </div>

        {/* Theme selector */}
        <button
          type="button"
          aria-label="Toggle workspace contrast theme"
          title={`Theme: ${themeMode === 'light' ? 'Light Industrial' : 'Slate Contrast'}`}
          onClick={() => setThemeMode(themeMode === 'light' ? 'slate' : 'light')}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border text-text-secondary hover:bg-workspace hover:text-text-main"
        >
          {themeMode === 'light' ? <Sun className="h-4 w-4" /> : <Monitor className="h-4 w-4" />}
        </button>

        {/* Notifications */}
        <div className="relative">
          <button
            type="button"
            aria-label="Notifications"
            onClick={() => setNotificationsOpen((prev) => !prev)}
            className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border text-text-secondary hover:bg-workspace hover:text-text-main"
          >
            <Bell className="h-4 w-4" />
          </button>
          {notificationsOpen ? (
            <div className="absolute right-0 mt-2 w-72 rounded-card border border-border bg-card p-3 shadow-lg z-40">
              <p className="text-xs font-semibold text-text-main">System Notifications</p>
              <p className="mt-1.5 text-xs text-text-secondary">
                No pending alerts. Live agent, document extraction, and conflict notifications will
                appear here once backend workflows are connected.
              </p>
            </div>
          ) : null}
        </div>

        {isAuthenticated ? (
          <button
            type="button"
            onClick={signOut}
            className="inline-flex h-9 items-center gap-2 rounded-lg border border-border px-2.5 text-xs font-medium text-text-main hover:bg-workspace"
          >
            <UserCircle2 className="h-4 w-4 text-primary" />
            <span className="hidden lg:inline">Sign out</span>
            <LogOut className="h-3.5 w-3.5" />
          </button>
        ) : (
          <Link
            to="/login"
            className="inline-flex h-9 items-center rounded-lg border border-border px-3 text-xs font-medium text-text-main hover:bg-workspace"
          >
            Sign in
          </Link>
        )}
      </div>
    </header>
  );
}
