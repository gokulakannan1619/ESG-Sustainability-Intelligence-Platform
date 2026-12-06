import { createContext } from 'react';
import type { ToastMessage, ToastType } from '@/types/common';
import type { CompanyOption, ThemeMode, WorkflowBadgeStatus } from '@/types/navigation';

export interface WorkspaceContextValue {
  companies: CompanyOption[];
  companiesLoading: boolean;
  companiesError: boolean;
  refreshCompanies: () => void;
  selectedCompanyId: string;
  selectedCompany: CompanyOption | undefined;
  setSelectedCompanyId: (id: string) => void;
  reportingYear: number;
  setReportingYear: (year: number) => void;
  sidebarCollapsed: boolean;
  toggleSidebarCollapsed: () => void;
  mobileSidebarOpen: boolean;
  setMobileSidebarOpen: (open: boolean) => void;
  themeMode: ThemeMode;
  setThemeMode: (mode: ThemeMode) => void;
  globalSearch: string;
  setGlobalSearch: (query: string) => void;
  workflowStatus: WorkflowBadgeStatus;
  setWorkflowStatus: (status: WorkflowBadgeStatus) => void;
}

export interface ToastInput {
  type: ToastType;
  title: string;
  description?: string;
}

export interface ToastContextValue {
  toasts: ToastMessage[];
  notify: (input: ToastInput) => void;
  dismiss: (id: string) => void;
}

export const WorkspaceContext = createContext<WorkspaceContextValue | undefined>(undefined);
export const ToastContext = createContext<ToastContextValue | undefined>(undefined);
