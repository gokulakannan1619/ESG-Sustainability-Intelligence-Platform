import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ToastProvider } from '@/contexts/ToastContext';
import { AuthProvider } from '@/contexts/AuthContext';
import { WorkspaceProvider } from '@/contexts/WorkspaceContext';
import { authService } from '@/services/authService';
import { ApiClientError } from '@/services/apiClient';
import {
  companiesService,
  dashboardService,
  datasetsService,
  metricsEvidenceService,
  questionnairesService,
} from '@/services/esgServices';
import { AgentsPage } from '@/pages/AgentsPage';
import { CompaniesPage } from '@/pages/CompaniesPage';
import { DatasetExplorerPage } from '@/pages/DatasetExplorerPage';
import { ESGMetricsPage } from '@/pages/ESGMetricsPage';
import { OverviewPage } from '@/pages/OverviewPage';
import { QuestionnairesPage } from '@/pages/QuestionnairesPage';
import { AGENT_CATALOG } from '@/constants/agents';

function wrap(ui: React.ReactNode) {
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
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <WorkspaceProvider>
          <ToastProvider>
            <MemoryRouter>{ui}</MemoryRouter>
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

describe('Phase 4 ESG Intelligence Screens', () => {
  it('renders Executive Overview Dashboard KPI cards without fabricated percentages', async () => {
    vi.spyOn(dashboardService, 'getSummary').mockResolvedValue({
      total_companies: 1,
      total_facilities: 0,
      uploaded_documents: 0,
      processed_documents: 0,
      total_questions: 0,
      answered_questions: 0,
      extraction_accuracy_pct: null,
      autofill_accuracy_pct: null,
      evidence_coverage_pct: null,
      web_evidence_count: 3,
      web_source_count: 1,
      web_evidence_last_saved_at: '2026-12-06T15:00:00+00:00',
      total_emissions_tco2e: null,
      open_conflicts: 0,
      scope_breakdown: [],
      monthly_emissions: [],
      resource_trends: [],
      esg_distribution: [],
      compliance_distribution: [],
      agent_activity: [],
      recent_uploads: [],
      pending_approvals: [],
      recent_workflows: [],
      unresolved_conflicts: [],
    });
    wrap(<OverviewPage />);
    expect(await screen.findByText('Total Companies')).toBeInTheDocument();
    expect(screen.getByText('Extraction Accuracy')).toBeInTheDocument();
    expect(screen.getByText('Evidence Coverage')).toBeInTheDocument();
    expect(screen.getByText('Open Conflicts')).toBeInTheDocument();
    expect(await screen.findByText('API Connected')).toBeInTheDocument();
    expect(
      screen.getByText(/1 public source\(s\) · 3 evidence record\(s\) saved for FY 2025/)
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Review or scrape public sources' })).toHaveAttribute(
      'href',
      '/evidence-viewer'
    );
    expect(screen.getByText('Measure Accuracy Against Verified Labels')).toBeInTheDocument();
  });

  it('reports an authentication requirement when the backend responds with 401', async () => {
    vi.spyOn(dashboardService, 'getSummary').mockRejectedValueOnce(
      new ApiClientError('Authentication required', 401)
    );

    wrap(<OverviewPage />);

    expect(await screen.findByText('Sign-In Required')).toBeInTheDocument();
    expect(screen.getByText(/your session has expired/i)).toBeInTheDocument();
    expect(screen.queryByText(/backend is not running/i)).not.toBeInTheDocument();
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
    vi.spyOn(datasetsService, 'list').mockResolvedValue([
      {
        id: 'company_esg_financial_dataset.csv',
        filename: 'company_esg_financial_dataset.csv',
        row_count: 11_000,
        columns: ['CompanyName', 'Year', 'ESG_Overall'],
        size_bytes: 1_226_405,
        modified_at: '2025-01-01T00:00:00Z',
      },
    ]);
    vi.spyOn(datasetsService, 'getRows').mockResolvedValue({
      dataset_id: 'company_esg_financial_dataset.csv',
      columns: ['CompanyID', 'CompanyName', 'Year', 'ESG_Overall'],
      items: [
        {
          CompanyID: '1',
          CompanyName: 'Company_1',
          Year: '2015',
          ESG_Overall: '57.0',
        },
      ],
      page: 1,
      page_size: 50,
      total: 11_000,
      modified_at: '2025-01-01T00:00:00Z',
    });
    vi.spyOn(metricsEvidenceService, 'listMetrics').mockResolvedValue([]);
    wrap(<ESGMetricsPage />);

    expect(await screen.findByText('Company_1')).toBeInTheDocument();
    expect(screen.getByText('57.0')).toBeInTheDocument();
    expect(screen.getByText('Scope 1')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Social' }));
    expect(screen.getByText('Workplace safety')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Governance' }));
    expect(screen.getByText('Board diversity')).toBeInTheDocument();
  });

  it('opens the full CSV explorer on the ESG financial dataset', async () => {
    vi.spyOn(datasetsService, 'list').mockResolvedValue([
      {
        id: 'AEP_hourly.csv',
        filename: 'AEP_hourly.csv',
        row_count: 100,
        columns: ['Datetime', 'AEP_MW'],
        size_bytes: 1000,
        modified_at: '2025-01-01T00:00:00Z',
      },
      {
        id: 'company_esg_financial_dataset.csv',
        filename: 'company_esg_financial_dataset.csv',
        row_count: 11_000,
        columns: ['CompanyName', 'Year', 'ESG_Overall'],
        size_bytes: 1_226_405,
        modified_at: '2025-01-01T00:00:00Z',
      },
    ]);
    const getDatasetRows = vi.spyOn(datasetsService, 'getRows').mockResolvedValue({
      dataset_id: 'company_esg_financial_dataset.csv',
      columns: ['CompanyName', 'Year', 'ESG_Overall'],
      items: [{ CompanyName: 'Company_1', Year: '2015', ESG_Overall: '57.0' }],
      page: 1,
      page_size: 50,
      total: 11_000,
      modified_at: '2025-01-01T00:00:00Z',
    });
    wrap(<DatasetExplorerPage />);

    expect(await screen.findByText('Company_1')).toBeInTheDocument();
    expect(getDatasetRows).toHaveBeenCalledWith('company_esg_financial_dataset.csv', {
      page: 1,
      page_size: 50,
      search: '',
    });
    expect(
      screen.getByRole('button', { name: /company_esg_financial_dataset\.csv/i })
    ).toHaveAttribute('aria-pressed', 'true');
  });

  it('shows dataset API failures as unavailable rather than an empty data directory', async () => {
    vi.spyOn(datasetsService, 'list').mockRejectedValue(new ApiClientError('Unauthorized', 401));
    wrap(<DatasetExplorerPage />);

    expect(await screen.findByText('Unavailable')).toBeInTheDocument();
    expect(screen.getByText(/Unable to load live data from the Flask API/)).toBeInTheDocument();
    expect(screen.queryByText('No CSV Datasets Found')).not.toBeInTheDocument();
  });

  it('imports a questionnaire using the selected real company ID', async () => {
    const user = userEvent.setup();
    const importQuestionnaire = vi.spyOn(questionnairesService, 'importFile').mockResolvedValue({
      id: 'questionnaire-1',
      company_id: 'real-company-1',
      title: 'Test Questionnaire',
      reporting_year: 2025,
      total_questions: 1,
      answered_questions: 0,
      status: 'draft',
      created_at: '2025-01-01T00:00:00Z',
    });
    vi.spyOn(questionnairesService, 'list').mockResolvedValue([]);
    wrap(<QuestionnairesPage />);

    const importInput = screen.getByLabelText(/import csv \/ excel/i);
    expect(importInput).toBeDisabled();
    await waitFor(() => expect(importInput).toBeEnabled());
    await user.upload(
      importInput,
      new File(['question_code,question_text\nQ1,Test question'], 'questionnaire.csv', {
        type: 'text/csv',
      })
    );

    expect(
      await screen.findByText('Questionnaire Imported & Semantically Mapped')
    ).toBeInTheDocument();
    const submittedForm = importQuestionnaire.mock.calls[0]?.[0];
    expect(submittedForm?.get('company_id')).toBe('real-company-1');
  });
});
