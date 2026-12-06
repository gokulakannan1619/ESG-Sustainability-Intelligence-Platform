import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Factory,
  FileCheck2,
  Files,
  Flame,
  Gauge,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import {
  BackendNotice,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  LoadingSkeleton,
} from '@/components/common';
import {
  ComplianceChart,
  EmissionsChart,
  KPICard,
  ResourceConsumptionChart,
  RecentActivity,
} from '@/components/dashboard';
import { PageHeader } from '@/components/layout';
import { useWorkspace } from '@/hooks/useWorkspace';
import { ApiClientError } from '@/services/apiClient';
import { dashboardService } from '@/services/esgServices';

export function OverviewPage() {
  const { selectedCompanyId, selectedCompany, reportingYear } = useWorkspace();

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['dashboard-summary', selectedCompanyId, reportingYear],
    queryFn: () => dashboardService.getSummary(selectedCompanyId, reportingYear),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });
  const apiResponded = error instanceof ApiClientError && error.status !== undefined;
  const authenticationRequired = error instanceof ApiClientError && error.status === 401;
  const backendErrorMessage = authenticationRequired
    ? 'The Flask API is reachable, but this dashboard request returned 401 Unauthorized. The frontend does not have a sign-in screen yet.'
    : apiResponded
      ? `The Flask API responded with HTTP ${error.status}.`
      : undefined;

  const formatPct = (val: number | null | undefined) => (val != null ? `${val.toFixed(1)}%` : '—');

  return (
    <div className="space-y-6">
      <PageHeader
        title="01. Executive Overview Dashboard"
        description={`${selectedCompany?.name ?? 'Workspace'} · Reporting Period FY ${reportingYear}`}
        badge={{
          label: data
            ? 'Live Backend Connected'
            : authenticationRequired
              ? 'Sign-In Required'
              : apiResponded
                ? 'Backend Error'
                : 'Awaiting Backend Connection',
          tone: data ? 'success' : 'warning',
        }}
      />

      {isError ? (
        <BackendNotice
          message={backendErrorMessage}
          backendConnected={apiResponded}
          signInHref={authenticationRequired ? '/login' : undefined}
          onRetry={authenticationRequired ? undefined : () => void refetch()}
        />
      ) : null}

      {isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <>
          {/* 11 Executive KPI Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KPICard
              title="Total Companies"
              value={data?.total_companies ?? 0}
              icon={Building2}
              tone="teal"
            />
            <KPICard
              title="Total Facilities"
              value={data?.total_facilities ?? 0}
              icon={Factory}
              tone="blue"
            />
            <KPICard
              title="Uploaded Documents"
              value={data?.uploaded_documents ?? 0}
              subtitle={`${data?.processed_documents ?? 0} processed`}
              icon={Files}
              tone="teal"
            />
            <KPICard
              title="Processed Documents"
              value={data?.processed_documents ?? 0}
              icon={FileCheck2}
              tone="success"
            />
            <KPICard
              title="Questionnaire Questions"
              value={data?.total_questions ?? 0}
              subtitle={`${data?.answered_questions ?? 0} answered`}
              icon={ClipboardCheck}
              tone="blue"
            />
            <KPICard
              title="Answered Questions"
              value={data?.answered_questions ?? 0}
              icon={CheckCircle2}
              tone="success"
            />
            <KPICard
              title="Extraction Accuracy"
              value={formatPct(data?.extraction_accuracy_pct)}
              subtitle="Measured vs ground truth"
              icon={Gauge}
              tone="teal"
            />
            <KPICard
              title="Auto-Fill Accuracy"
              value={formatPct(data?.autofill_accuracy_pct)}
              subtitle="Evaluated answers"
              icon={Sparkles}
              tone="blue"
            />
            <KPICard
              title="Evidence Coverage"
              value={formatPct(data?.evidence_coverage_pct)}
              subtitle="Valid evidence linked"
              icon={ShieldCheck}
              tone="success"
            />
            <KPICard
              title="Total Emissions (tCO2e)"
              value={
                data?.total_emissions_tco2e != null
                  ? data.total_emissions_tco2e.toLocaleString()
                  : '—'
              }
              subtitle="Deterministic Scope 1–3"
              icon={Flame}
              tone="warning"
            />
            <KPICard
              title="Open Conflicts"
              value={data?.open_conflicts ?? 0}
              icon={AlertTriangle}
              tone={(data?.open_conflicts ?? 0) > 0 ? 'danger' : 'neutral'}
            />
          </div>

          <EmissionsChart
            scopeData={data?.scope_breakdown ?? []}
            monthlyData={data?.monthly_emissions ?? []}
          />

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <ResourceConsumptionChart data={data?.resource_trends ?? []} />
            <Card>
              <CardHeader
                title="AI Agent Execution Activity"
                subtitle="Completed runs and errors across the 12 autonomous agents"
              />
              <CardBody>
                {!data || data.agent_activity.length === 0 ? (
                  <EmptyState
                    title="No Agent Activity Yet"
                    description="Trigger a document extraction or questionnaire auto-fill workflow to record agent execution metrics."
                  />
                ) : (
                  <ul className="divide-y divide-border text-sm">
                    {data.agent_activity.map((item) => (
                      <li key={item.agent} className="flex items-center justify-between py-2">
                        <span className="font-medium text-text-main">{item.agent}</span>
                        <span className="text-xs text-text-secondary">
                          {item.runs} runs · {item.errors} errors
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </CardBody>
            </Card>
          </div>

          <ComplianceChart
            esgDistribution={(data?.esg_distribution ?? []).map((d) => ({
              label: d.category,
              count: d.count,
            }))}
            complianceDistribution={(data?.compliance_distribution ?? []).map((d) => ({
              label: d.status,
              count: d.count,
            }))}
          />

          <RecentActivity
            recentUploads={data?.recent_uploads ?? []}
            pendingApprovals={data?.pending_approvals ?? []}
            recentWorkflows={data?.recent_workflows ?? []}
            unresolvedConflicts={data?.unresolved_conflicts ?? []}
          />
        </>
      )}
    </div>
  );
}
