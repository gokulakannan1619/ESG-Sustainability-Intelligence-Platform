import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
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
  Globe2,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  BackendNotice,
  Button,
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
import { useToast } from '@/hooks/useToast';
import { ApiClientError } from '@/services/apiClient';
import { dashboardService, qualityService } from '@/services/esgServices';
import type { GroundTruthAnswer, GroundTruthMetric } from '@/types/esg';

function isGroundTruthMetric(value: unknown): value is GroundTruthMetric {
  if (typeof value !== 'object' || value === null) return false;
  const metric = value as Record<string, unknown>;
  return (
    typeof metric.metric_name === 'string' &&
    typeof metric.normalized_value === 'number' &&
    Number.isFinite(metric.normalized_value) &&
    typeof metric.normalized_unit === 'string'
  );
}

function isGroundTruthAnswer(value: unknown): value is GroundTruthAnswer {
  if (typeof value !== 'object' || value === null) return false;
  const answer = value as Record<string, unknown>;
  return typeof answer.question_id === 'string' && typeof answer.answer === 'string';
}

export function OverviewPage() {
  const { selectedCompanyId, selectedCompany, reportingYear } = useWorkspace();
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const [metricLabels, setMetricLabels] = useState('[]');
  const [answerLabels, setAnswerLabels] = useState('[]');
  const [evaluationInputError, setEvaluationInputError] = useState<string | null>(null);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['dashboard-summary', selectedCompanyId, reportingYear],
    queryFn: () => dashboardService.getSummary(selectedCompanyId, reportingYear),
    enabled: Boolean(selectedCompanyId),
    refetchInterval: 5000,
    retry: false,
  });
  const evaluationMutation = useMutation({
    mutationFn: qualityService.evaluate,
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['dashboard-summary', selectedCompanyId, reportingYear],
      });
      notify({ type: 'success', title: 'Ground-truth evaluation saved' });
    },
    onError: (evaluationError: Error) => {
      notify({
        type: 'error',
        title: 'Ground-truth evaluation failed',
        description: evaluationError.message,
      });
    },
  });

  const submitGroundTruth = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setEvaluationInputError(null);
    try {
      const parsedMetrics: unknown = JSON.parse(metricLabels);
      const parsedAnswers: unknown = JSON.parse(answerLabels);
      if (
        !Array.isArray(parsedMetrics) ||
        parsedMetrics.length === 0 ||
        !parsedMetrics.every(isGroundTruthMetric)
      ) {
        throw new Error(
          'Metrics must be a non-empty JSON array with metric_name, normalized_value, and normalized_unit.'
        );
      }
      if (!Array.isArray(parsedAnswers) || !parsedAnswers.every(isGroundTruthAnswer)) {
        throw new Error('Answers must be a JSON array with question_id and answer fields.');
      }
      evaluationMutation.mutate({
        company_id: selectedCompany?.id ?? selectedCompanyId,
        reporting_year: reportingYear,
        expected_metrics: parsedMetrics,
        expected_answers: parsedAnswers,
      });
    } catch (parseError) {
      setEvaluationInputError(
        parseError instanceof Error ? parseError.message : 'Ground-truth JSON is invalid.'
      );
    }
  };
  const apiResponded = error instanceof ApiClientError && error.status !== undefined;
  const authenticationRequired = error instanceof ApiClientError && error.status === 401;
  const backendErrorMessage = authenticationRequired
    ? 'The Flask API is reachable, but your session has expired. Sign in again to continue.'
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
            ? 'API Connected'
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

      {data && !isLoading ? (
        <Card>
          <CardHeader
            title="Public-source data status"
            subtitle="API connectivity does not mean external disclosures were refreshed."
          />
          <CardBody>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3">
                <Globe2 className="mt-0.5 h-5 w-5 text-teal-600" aria-hidden="true" />
                <div className="text-sm">
                  <p className="font-medium text-text-main">
                    {data.web_source_count} public source(s) · {data.web_evidence_count} evidence
                    record(s) saved for FY {reportingYear}
                  </p>
                  <p className="text-text-secondary">
                    {data.web_evidence_last_saved_at
                      ? `Latest evidence saved ${new Intl.DateTimeFormat(undefined, {
                          dateStyle: 'medium',
                          timeStyle: 'short',
                        }).format(new Date(data.web_evidence_last_saved_at))}`
                      : 'No public-source evidence has been saved for this company and year.'}{' '}
                    Run a scrape or workflow to refresh public data.
                  </p>
                </div>
              </div>
              <Link
                to="/evidence-viewer"
                className="shrink-0 text-sm font-medium text-teal-700 underline underline-offset-2"
              >
                Review or scrape public sources
              </Link>
            </div>
          </CardBody>
        </Card>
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

          <Card>
            <CardHeader
              title="Measure Accuracy Against Verified Labels"
              subtitle="Only submit values checked against a trusted source; these labels determine the reported accuracy."
            />
            <CardBody>
              <form className="space-y-4" onSubmit={submitGroundTruth}>
                <div className="grid gap-4 lg:grid-cols-2">
                  <label className="text-xs font-medium text-text-main">
                    Expected metric labels (JSON array)
                    <textarea
                      aria-label="Expected metric labels"
                      value={metricLabels}
                      onChange={(event) => setMetricLabels(event.target.value)}
                      placeholder='[{"metric_name":"Scope 1 Emissions","normalized_value":150,"normalized_unit":"tCO2e"}]'
                      rows={5}
                      className="mt-1 w-full rounded-lg border border-border bg-card p-3 font-mono text-xs"
                    />
                  </label>
                  <label className="text-xs font-medium text-text-main">
                    Expected questionnaire answers (optional JSON array)
                    <textarea
                      aria-label="Expected questionnaire answers"
                      value={answerLabels}
                      onChange={(event) => setAnswerLabels(event.target.value)}
                      placeholder='[{"question_id":"question-uuid","answer":"Verified answer from source"}]'
                      rows={5}
                      className="mt-1 w-full rounded-lg border border-border bg-card p-3 font-mono text-xs"
                    />
                  </label>
                </div>
                {evaluationInputError ? (
                  <p role="alert" className="text-sm text-danger">
                    {evaluationInputError}
                  </p>
                ) : null}
                <div className="flex flex-wrap items-center gap-3">
                  <Button
                    type="submit"
                    loading={evaluationMutation.isPending}
                    disabled={!(selectedCompany?.id ?? selectedCompanyId)}
                  >
                    Evaluate Verified Labels
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => {
                      setMetricLabels(
                        JSON.stringify(
                          [
                            {
                              metric_name: 'Scope 1 Emissions',
                              normalized_value: 4520,
                              normalized_unit: 'tCO2e',
                            },
                            {
                              metric_name: 'Scope 2 Emissions',
                              normalized_value: 25100,
                              normalized_unit: 'tCO2e',
                            },
                          ],
                          null,
                          2
                        )
                      );
                      setEvaluationInputError(null);
                    }}
                  >
                    Load Sample Labels
                  </Button>
                  {evaluationMutation.data ? (
                    <span className="text-xs text-text-secondary" role="status">
                      Saved {evaluationMutation.data.expected_metrics} metric labels and{' '}
                      {evaluationMutation.data.expected_answers} answer labels.
                    </span>
                  ) : null}
                </div>
              </form>
            </CardBody>
          </Card>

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
