import { Navigate, Route, Routes } from 'react-router-dom';
import { MainLayout } from '@/components/layout';
import { AgentsPage } from '@/pages/AgentsPage';
import { AuditPage } from '@/pages/AuditPage';
import { CarbonCalculatorPage } from '@/pages/CarbonCalculatorPage';
import { CompaniesPage } from '@/pages/CompaniesPage';
import { CompliancePage } from '@/pages/CompliancePage';
import { ConflictsPage } from '@/pages/ConflictsPage';
import { DocumentsPage } from '@/pages/DocumentsPage';
import { ESGMetricsPage } from '@/pages/ESGMetricsPage';
import { EvidenceExplorerPage } from '@/pages/EvidenceExplorerPage';
import { EvidenceViewerPage } from '@/pages/EvidenceViewerPage';
import { FacilitiesPage } from '@/pages/FacilitiesPage';
import { LogsPage } from '@/pages/LogsPage';
import { OverviewPage } from '@/pages/OverviewPage';
import { QuestionnaireReviewPage } from '@/pages/QuestionnaireReviewPage';
import { QuestionnairesPage } from '@/pages/QuestionnairesPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { UsersPage } from '@/pages/UsersPage';
import { WorkflowsPage } from '@/pages/WorkflowsPage';

export function AppRouter() {
  return (
    <Routes>
      <Route element={<MainLayout />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/companies" element={<CompaniesPage />} />
        <Route path="/facilities" element={<FacilitiesPage />} />
        <Route path="/documents" element={<DocumentsPage />} />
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
