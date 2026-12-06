import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ToastProvider } from '@/contexts/ToastContext';
import { AuthProvider } from '@/contexts/AuthContext';
import { WorkspaceProvider } from '@/contexts/WorkspaceContext';
import { authService } from '@/services/authService';
import { companiesService, dashboardService } from '@/services/esgServices';
import { ApiClientError } from '@/services/apiClient';
import { AppRouter } from '@/routes/AppRouter';

const EXPECTED_SIDEBAR_LABELS = [
  'Overview',
  'Companies',
  'Facilities',
  'Documents',
  'Evidence Viewer',
  'Questionnaires',
  'ESG Metrics',
  'CSV Data Explorer',
  'Evidence Explorer',
  'Carbon Calculator',
  'Compliance Center',
  'Conflict Resolution',
  'AI Agent Center',
  'Workflow Monitoring',
  'Execution Logs',
  'Reports',
  'Audit History',
  'Users & Roles',
  'Settings',
];

function renderWithRouter(initialEntries = ['/']) {
  vi.spyOn(authService, 'me').mockResolvedValue({
    id: 'user-1',
    full_name: 'Local User',
    email: 'user@local.test',
    role: 'Administrator',
    company_access: [],
    active: true,
  });
  vi.spyOn(companiesService, 'list').mockResolvedValue([
    {
      id: 'real-company-1',
      name: 'Actual Steel Ltd.',
      industry: 'Steel Manufacturing',
      location: 'Chennai',
      reporting_period: 'FY 2025',
      frameworks: ['BRSR'],
      created_at: '2025-01-01T00:00:00Z',
    },
  ]);
  vi.spyOn(dashboardService, 'getSummary').mockRejectedValue(
    new ApiClientError('Authentication required', 401)
  );
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <WorkspaceProvider>
          <ToastProvider>
            <MemoryRouter initialEntries={initialEntries}>
              <AppRouter />
            </MemoryRouter>
          </ToastProvider>
        </WorkspaceProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

afterEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe('MainLayout, Sidebar, and TopNavbar', () => {
  it('renders all primary sidebar navigation items after restoring the session', async () => {
    renderWithRouter();
    const nav = await screen.findByRole('navigation', { name: /primary sidebar navigation/i });
    for (const label of EXPECTED_SIDEBAR_LABELS) {
      expect(within(nav).getByText(label)).toBeInTheDocument();
    }
  });

  it('loads real company IDs into the workspace selector', async () => {
    renderWithRouter();

    const selector = await screen.findByRole('combobox', { name: /select company/i });
    expect(await screen.findByRole('option', { name: 'Actual Steel Ltd.' })).toBeInTheDocument();
    expect(selector).toHaveValue('real-company-1');
    expect(screen.queryByRole('option', { name: /Apex Manufacturing/i })).not.toBeInTheDocument();
  });

  it('navigates between screens and updates breadcrumbs and page header', async () => {
    const user = userEvent.setup();
    renderWithRouter();

    const nav = await screen.findByRole('navigation', { name: /primary sidebar navigation/i });
    await user.click(within(nav).getByText('Carbon Calculator'));

    expect(screen.getByRole('heading', { name: /09\. Carbon Calculator/i })).toBeInTheDocument();
    const breadcrumb = screen.getByRole('navigation', { name: /breadcrumb/i });
    expect(within(breadcrumb).getByText('Carbon Calculator')).toBeInTheDocument();
  });

  it('collapses the desktop sidebar and switches reporting year', async () => {
    const user = userEvent.setup();
    renderWithRouter();

    const collapseBtn = await screen.findByRole('button', { name: /collapse sidebar/i });
    await user.click(collapseBtn);
    expect(screen.getByRole('button', { name: /expand sidebar/i })).toBeInTheDocument();

    const yearSelect = screen.getByLabelText(/select reporting year/i);
    await user.selectOptions(yearSelect, '2024');
    expect(screen.getByText(/Reporting Period FY 2024/i)).toBeInTheDocument();
  });
});
