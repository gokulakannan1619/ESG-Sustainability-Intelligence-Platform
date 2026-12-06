import { useQuery } from '@tanstack/react-query';
import { useCallback, useMemo, useState, type ReactNode } from 'react';
import { WorkspaceContext, type WorkspaceContextValue } from '@/contexts/contextStores';
import { useAuth } from '@/hooks/useAuth';
import { companiesService } from '@/services/esgServices';
import type { CompanyOption, ThemeMode, WorkflowBadgeStatus } from '@/types/navigation';

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated } = useAuth();
  const [preferredCompanyId, setPreferredCompanyId] = useState(
    () => window.localStorage.getItem('esg_selected_company_id') ?? ''
  );
  const companiesQuery = useQuery({
    queryKey: ['companies'],
    queryFn: companiesService.list,
    enabled: isAuthenticated,
    retry: false,
  });
  const { refetch: refetchCompanies } = companiesQuery;
  const companies = useMemo<CompanyOption[]>(
    () =>
      (companiesQuery.data ?? []).map((company) => ({
        id: company.id,
        name: company.name,
        industry: company.industry,
      })),
    [companiesQuery.data]
  );
  const selectedCompanyId = companies.some((company) => company.id === preferredCompanyId)
    ? preferredCompanyId
    : (companies[0]?.id ?? '');
  const setSelectedCompanyId = useCallback((id: string) => {
    setPreferredCompanyId(id);
    if (id) {
      window.localStorage.setItem('esg_selected_company_id', id);
    } else {
      window.localStorage.removeItem('esg_selected_company_id');
    }
  }, []);
  const refreshCompanies = useCallback(() => {
    void refetchCompanies();
  }, [refetchCompanies]);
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
      companiesLoading: companiesQuery.isLoading,
      companiesError: companiesQuery.isError,
      refreshCompanies,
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
      companiesQuery.isLoading,
      companiesQuery.isError,
      refreshCompanies,
      selectedCompanyId,
      selectedCompany,
      setSelectedCompanyId,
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
