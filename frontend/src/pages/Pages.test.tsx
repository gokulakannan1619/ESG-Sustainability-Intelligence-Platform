import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { ToastProvider } from '@/contexts/ToastContext';
import { WorkspaceProvider } from '@/contexts/WorkspaceContext';
import { AgentsPage } from '@/pages/AgentsPage';
import { CompaniesPage } from '@/pages/CompaniesPage';
import { ESGMetricsPage } from '@/pages/ESGMetricsPage';
import { OverviewPage } from '@/pages/OverviewPage';
import { AGENT_CATALOG } from '@/constants/agents';

function wrap(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <WorkspaceProvider>
        <ToastProvider>
          <MemoryRouter>{ui}</MemoryRouter>
        </ToastProvider>
      </WorkspaceProvider>
    </QueryClientProvider>
  );
}

describe('Phase 4 ESG Intelligence Screens', () => {
  it('renders Executive Overview Dashboard KPI cards without fabricated percentages', async () => {
    wrap(<OverviewPage />);
    expect(await screen.findByText('Total Companies')).toBeInTheDocument();
    expect(screen.getByText('Extraction Accuracy')).toBeInTheDocument();
    expect(screen.getByText('Evidence Coverage')).toBeInTheDocument();
    expect(screen.getByText('Open Conflicts')).toBeInTheDocument();
  });

  it('validates Company creation form with React Hook Form and Zod', async () => {
    const user = userEvent.setup();
    wrap(<CompaniesPage />);

    await user.click(screen.getByRole('button', { name: /add company/i }));
    await user.click(screen.getByRole('button', { name: /create company/i }));

    expect(await screen.findByText('Company name is required')).toBeInTheDocument();
    expect(screen.getByText('Industry is required')).toBeInTheDocument();
  });

  it('renders all 12 autonomous agent cards and toggles schema details', async () => {
    const user = userEvent.setup();
    wrap(<AgentsPage />);

    expect(screen.getByText('12 Registered Agents')).toBeInTheDocument();
    for (const agent of AGENT_CATALOG) {
      expect(screen.getByText(agent.name)).toBeInTheDocument();
    }

    const schemaButtons = screen.getAllByRole('button', { name: /schemas & history/i });
    expect(schemaButtons).toHaveLength(12);
    await user.click(schemaButtons[0]!);
    expect(screen.getByText('Input Schema')).toBeInTheDocument();
    expect(screen.getByText('Output Schema')).toBeInTheDocument();
  });

  it('switches Environmental, Social, and Governance tabs in ESGMetricsPage', async () => {
    const user = userEvent.setup();
    wrap(<ESGMetricsPage />);

    expect(screen.getByText('Scope 1')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Social' }));
    expect(screen.getByText('Workplace safety')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Governance' }));
    expect(screen.getByText('Board diversity')).toBeInTheDocument();
  });
});
