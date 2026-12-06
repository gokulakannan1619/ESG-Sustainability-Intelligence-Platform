import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { ToastProvider } from '@/contexts/ToastContext';
import { WorkspaceProvider } from '@/contexts/WorkspaceContext';
import { AppRouter } from '@/routes/AppRouter';

const EXPECTED_SIDEBAR_LABELS = [
  'Overview',
  'Companies',
  'Facilities',
  'Documents',
  'Evidence Viewer',
  'Questionnaires',
  'ESG Metrics',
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
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <WorkspaceProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={initialEntries}>
            <AppRouter />
          </MemoryRouter>
        </ToastProvider>
      </WorkspaceProvider>
    </QueryClientProvider>
  );
}

describe('MainLayout, Sidebar, and TopNavbar', () => {
  it('renders all 18 primary sidebar navigation items', () => {
    renderWithRouter();
    const nav = screen.getByRole('navigation', { name: /primary sidebar navigation/i });
    for (const label of EXPECTED_SIDEBAR_LABELS) {
      expect(within(nav).getByText(label)).toBeInTheDocument();
    }
  });

  it('navigates between screens and updates breadcrumbs and page header', async () => {
    const user = userEvent.setup();
    renderWithRouter();

    const nav = screen.getByRole('navigation', { name: /primary sidebar navigation/i });
    await user.click(within(nav).getByText('Carbon Calculator'));

    expect(screen.getByRole('heading', { name: /09\. Carbon Calculator/i })).toBeInTheDocument();
    const breadcrumb = screen.getByRole('navigation', { name: /breadcrumb/i });
    expect(within(breadcrumb).getByText('Carbon Calculator')).toBeInTheDocument();
  });

  it('collapses the desktop sidebar and switches reporting year', async () => {
    const user = userEvent.setup();
    renderWithRouter();

    const collapseBtn = screen.getByRole('button', { name: /collapse sidebar/i });
    await user.click(collapseBtn);
    expect(screen.getByRole('button', { name: /expand sidebar/i })).toBeInTheDocument();

    const yearSelect = screen.getByLabelText(/select reporting year/i);
    await user.selectOptions(yearSelect, '2024');
    expect(screen.getByText(/Reporting Period FY 2024/i)).toBeInTheDocument();
  });
});
