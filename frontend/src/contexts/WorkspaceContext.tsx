import { useCallback, useMemo, useState, type ReactNode } from 'react';
import { WorkspaceContext, type WorkspaceContextValue } from '@/contexts/contextStores';
import type { CompanyOption, ThemeMode, WorkflowBadgeStatus } from '@/types/navigation';

const DEMO_COMPANIES: CompanyOption[] = [
  {
    id: 'demo-apex-mfg',
    name: 'Apex Manufacturing Ltd. (Demo Workspace)',
    industry: 'Industrial Manufacturing',
    isDemo: true,
  },
  {
    id: 'demo-veridian-energy',
    name: 'Veridian Materials Corp. (Demo Workspace)',
    industry: 'Specialty Chemicals',
    isDemo: true,
  },
];

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [companies] = useState<CompanyOption[]>(DEMO_COMPANIES);
  const [selectedCompanyId, setSelectedCompanyId] = useState<string>(
    DEMO_COMPANIES[0]?.id ?? ''
  );
  const [reportingYear, setReportingYear] = useState<number>(2025);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState<boolean>(false);
  const [themeMode, setThemeMode] = useState<ThemeMode>('light');
  const [globalSearch, setGlobalSearch] = useState<string>('');
  const [workflowStatus, setWorkflowStatus] = useState<WorkflowBadgeStatus>('idle');

  const toggleSidebarCollapsed = useCallback(() => {
    setSidebarCollapsed((prev) => !prev);
  }, []);

  const selectedCompany = useMemo(
    () => companies.find((c) => c.id === selectedCompanyId),
    [companies, selectedCompanyId]
  );

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      companies,
      selectedCompanyId,
      selectedCompany,
      setSelectedCompanyId,
      reportingYear,
      setReportingYear,
      sidebarCollapsed,
      toggleSidebarCollapsed,
      mobileSidebarOpen,
      setMobileSidebarOpen,
      themeMode,
      setThemeMode,
      globalSearch,
      setGlobalSearch,
      workflowStatus,
      setWorkflowStatus,
    }),
    [
      companies,
      selectedCompanyId,
      selectedCompany,
      reportingYear,
      sidebarCollapsed,
      toggleSidebarCollapsed,
      mobileSidebarOpen,
      themeMode,
      globalSearch,
      workflowStatus,
    ]
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}
