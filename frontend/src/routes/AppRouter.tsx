import type { ReactNode } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { MainLayout } from '@/components/layout';
import { useAuth } from '@/hooks/useAuth';
import { AgentsPage } from '@/pages/AgentsPage';
import { AuditPage } from '@/pages/AuditPage';
import { CarbonCalculatorPage } from '@/pages/CarbonCalculatorPage';
import { CompaniesPage } from '@/pages/CompaniesPage';
import { CompliancePage } from '@/pages/CompliancePage';
import { ConflictsPage } from '@/pages/ConflictsPage';
import { DocumentsPage } from '@/pages/DocumentsPage';
import { DatasetExplorerPage } from '@/pages/DatasetExplorerPage';
import { ESGMetricsPage } from '@/pages/ESGMetricsPage';
import { EvidenceExplorerPage } from '@/pages/EvidenceExplorerPage';
import { EvidenceViewerPage } from '@/pages/EvidenceViewerPage';
import { FacilitiesPage } from '@/pages/FacilitiesPage';
import { LogsPage } from '@/pages/LogsPage';
import { LoginPage } from '@/pages/LoginPage';
import { OverviewPage } from '@/pages/OverviewPage';
import { QuestionnaireReviewPage } from '@/pages/QuestionnaireReviewPage';
import { QuestionnairesPage } from '@/pages/QuestionnairesPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { UsersPage } from '@/pages/UsersPage';
import { WorkflowsPage } from '@/pages/WorkflowsPage';

function RequireAuth({ children }: { children: ReactNode }) {
  const location = useLocation();
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return <div role="status" className="p-6 text-sm text-text-secondary">Restoring session…</div>;
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children;
}

export function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <MainLayout />
          </RequireAuth>
        }
      >
        <Route path="/" element={<OverviewPage />} />
        <Route path="/companies" element={<CompaniesPage />} />
        <Route path="/facilities" element={<FacilitiesPage />} />
        <Route path="/documents" element={<DocumentsPage />} />
        <Route path="/datasets" element={<DatasetExplorerPage />} />
        <Route path="/evidence-viewer" element={<EvidenceViewerPage />} />
        <Route path="/questionnaires" element={<QuestionnairesPage />} />
        <Route path="/questionnaires/review" element={<QuestionnaireReviewPage />} />
        <Route path="/esg-metrics" element={<ESGMetricsPage />} />
        <Route path="/evidence-explorer" element={<EvidenceExplorerPage />} />
        <Route path="/carbon-calculator" element={<CarbonCalculatorPage />} />
        <Route path="/compliance" element={<CompliancePage />} />
        <Route path="/conflicts" element={<ConflictsPage />} />
        <Route path="/agents" element={<AgentsPage />} />
        <Route path="/workflows" element={<WorkflowsPage />} />
        <Route path="/logs" element={<LogsPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/users" element={<UsersPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
