import type { LucideIcon } from 'lucide-react';

export type NavGroupId =
  | 'main'
  | 'data'
  | 'management'
  | 'ai'
  | 'reporting'
  | 'admin';

export interface NavItem {
  id: string;
  label: string;
  path: string;
  icon: LucideIcon;
  group: NavGroupId;
  description: string;
  screenNumber: string;
}

export interface NavGroup {
  id: NavGroupId;
  label: string;
  items: NavItem[];
}

export interface BreadcrumbItem {
  label: string;
  path?: string;
}

export interface CompanyOption {
  id: string;
  name: string;
  industry: string;
  isDemo?: boolean;
}

export type ThemeMode = 'light' | 'slate';

export type WorkflowBadgeStatus = 'idle' | 'running' | 'attention' | 'error';
