import { Activity, AlertTriangle, CheckSquare, FileText } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Card, CardBody, CardHeader, EmptyState, StatusBadge } from '@/components/common';
import type { ConflictRecord, ESGDocument, QuestionAnswerItem, WorkflowRun } from '@/types/esg';

interface RecentActivityProps {
  recentUploads: ESGDocument[];
  pendingApprovals: QuestionAnswerItem[];
  recentWorkflows: WorkflowRun[];
  unresolvedConflicts: ConflictRecord[];
}

export function RecentActivity({
  recentUploads,
  pendingApprovals,
  recentWorkflows,
  unresolvedConflicts,
}: RecentActivityProps) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader
          title="Recent Uploads"
          action={
            <Link to="/documents" className="text-xs font-medium text-primary hover:underline">
              View all
            </Link>
          }
        />
        <CardBody>
          {recentUploads.length === 0 ? (
            <EmptyState
              icon={<FileText className="h-5 w-5" />}
              title="No Recent Uploads"
              description="Uploaded PDFs, spreadsheets, Word docs, and images will appear here."
            />
          ) : (
            <ul className="divide-y divide-border">
              {recentUploads.map((doc) => (
                <li key={doc.id} className="flex items-center justify-between py-2.5 text-sm">
                  <span className="truncate font-medium text-text-main">{doc.filename}</span>
                  <StatusBadge label={doc.status} />
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Pending Approvals"
          action={
            <Link
              to="/questionnaires/review"
              className="text-xs font-medium text-primary hover:underline"
            >
              Review queue
            </Link>
          }
        />
        <CardBody>
          {pendingApprovals.length === 0 ? (
            <EmptyState
              icon={<CheckSquare className="h-5 w-5" />}
              title="No Pending Approvals"
              description="AI-generated questionnaire answers awaiting human review will appear here."
            />
          ) : (
            <ul className="divide-y divide-border">
              {pendingApprovals.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-2 py-2.5 text-sm">
                  <span className="truncate text-text-main">{item.question_text}</span>
                  <StatusBadge label={item.status} />
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Recent Workflows"
          action={
            <Link to="/workflows" className="text-xs font-medium text-primary hover:underline">
              Monitor
            </Link>
          }
        />
        <CardBody>
          {recentWorkflows.length === 0 ? (
            <EmptyState
              icon={<Activity className="h-5 w-5" />}
              title="No Workflow Runs Yet"
              description="LangGraph multi-agent runs and checkpoints will appear here once triggered."
            />
          ) : (
            <ul className="divide-y divide-border">
              {recentWorkflows.map((wf) => (
                <li key={wf.id} className="flex items-center justify-between gap-2 py-2.5 text-sm">
                  <span className="truncate text-text-main">{wf.objective}</span>
                  <StatusBadge label={wf.status} />
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Unresolved Conflicts"
          action={
            <Link to="/conflicts" className="text-xs font-medium text-primary hover:underline">
              Resolve
            </Link>
          }
        />
        <CardBody>
          {unresolvedConflicts.length === 0 ? (
            <EmptyState
              icon={<AlertTriangle className="h-5 w-5" />}
              title="No Unresolved Conflicts"
              description="Conflicting metric values detected by VerificationAgent will appear here."
            />
          ) : (
            <ul className="divide-y divide-border">
              {unresolvedConflicts.map((c) => (
                <li key={c.id} className="flex items-center justify-between gap-2 py-2.5 text-sm">
                  <span className="truncate text-text-main">{c.metric_name}</span>
                  <StatusBadge label={c.status} />
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
