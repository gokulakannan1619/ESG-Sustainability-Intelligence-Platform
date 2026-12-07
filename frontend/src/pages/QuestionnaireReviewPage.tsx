import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import {
  BackendNotice,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  FilterDropdown,
  LoadingSkeleton,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import {
  AnswerEditor,
  ApprovalActions,
  EvidenceViewer,
  QuestionCard,
} from '@/components/questionnaires';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { questionnairesService } from '@/services/esgServices';
import type { QuestionAnswerItem } from '@/types/esg';

export function QuestionnaireReviewPage() {
  const { selectedCompanyId } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const qidParam = searchParams.get('qid') ?? '';
  const [selectedQuestion, setSelectedQuestion] = useState<QuestionAnswerItem | null>(null);
  const [statusFilter, setStatusFilter] = useState('');

  const questionnairesQuery = useQuery({
    queryKey: ['questionnaires', selectedCompanyId],
    queryFn: () => questionnairesService.list(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const activeQid = qidParam || questionnairesQuery.data?.[0]?.id || '';

  const questionsQuery = useQuery({
    queryKey: ['questionnaire-questions', activeQid],
    queryFn: () => questionnairesService.listQuestions(activeQid, 1, 50),
    enabled: Boolean(activeQid),
    retry: false,
  });

  const items = (questionsQuery.data?.items ?? []).filter(
    (item) => !statusFilter || item.status === statusFilter
  );
  const activeItem = selectedQuestion ?? items[0] ?? null;

  const approveMutation = useMutation({
    mutationFn: (id: string) => questionnairesService.approveAnswer(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['questionnaire-questions'] });
      notify({ type: 'success', title: 'Answer Approved' });
    },
    onError: (err: Error) => notify({ type: 'error', title: 'Approve Failed', description: err.message }),
  });

  const rejectMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      questionnairesService.rejectAnswer(id, reason),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['questionnaire-questions'] });
      notify({ type: 'warning', title: 'Answer Rejected with Reason Recorded' });
    },
    onError: (err: Error) => notify({ type: 'error', title: 'Reject Failed', description: err.message }),
  });

  const editMutation = useMutation({
    mutationFn: ({ id, text }: { id: string; text: string }) =>
      questionnairesService.updateAnswer(id, text),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['questionnaire-questions'] });
      notify({ type: 'success', title: 'Answer Saved' });
    },
    onError: (err: Error) => notify({ type: 'error', title: 'Save Failed', description: err.message }),
  });

  const reevaluateMutation = useMutation({
    mutationFn: (id: string) => questionnairesService.reevaluateAnswer(id),
    onSuccess: (res) =>
      notify({ type: 'info', title: 'Re-evaluation Queued', description: `Workflow ${res.workflow_id}` }),
    onError: (err: Error) =>
      notify({ type: 'error', title: 'Re-evaluation Failed', description: err.message }),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="07. Questionnaire Answer Review"
        description="Three-column verification workspace: Question, AI Grounded Answer, and Supporting Evidence."
        actions={
          <div className="flex flex-wrap gap-2">
            <FilterDropdown
              ariaLabel="Select questionnaire"
              value={activeQid}
              onChange={(val) => setSearchParams(val ? { qid: val } : {})}
              placeholder="Select Questionnaire"
              options={(questionnairesQuery.data ?? []).map((q) => ({
                value: q.id,
                label: q.title,
              }))}
            />
            <FilterDropdown
              ariaLabel="Filter question status"
              value={statusFilter}
              onChange={setStatusFilter}
              placeholder="All Statuses"
              options={[
                { value: 'Pending Review', label: 'Pending Review' },
                { value: 'Verified', label: 'Verified' },
                { value: 'Conflict Detected', label: 'Conflict Detected' },
                { value: 'Not Found', label: 'Not Found' },
                { value: 'Approved', label: 'Approved' },
                { value: 'Rejected', label: 'Rejected' },
              ]}
            />
          </div>
        }
      />

      {questionnairesQuery.isError ? (
        <BackendNotice onRetry={() => void questionnairesQuery.refetch()} />
      ) : null}

      {questionsQuery.isLoading ? (
        <LoadingSkeleton rows={5} />
      ) : items.length === 0 || !activeItem ? (
        <EmptyState
          title="No Questions to Review"
          description="Import a questionnaire and run Auto-Fill to populate grounded answers and evidence citations here."
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Column 1: Questions */}
          <div className="space-y-3 lg:col-span-4 lg:max-h-[calc(100vh-190px)] lg:overflow-y-auto lg:pr-1">
            {items.map((item) => (
              <QuestionCard
                key={item.id}
                item={item}
                selected={activeItem.id === item.id}
                onSelect={setSelectedQuestion}
              />
            ))}
          </div>

          {/* Column 2: AI Answer & Actions */}
          <div className="space-y-4 lg:col-span-4 lg:sticky lg:top-[84px] lg:self-start">
            <AnswerEditor
              key={activeItem.id}
              item={activeItem}
              isSaving={editMutation.isPending}
              onSaveEdit={(id, text) => editMutation.mutate({ id, text })}
            />
            <Card>
              <CardHeader
                title={activeItem.question_code}
                subtitle={activeItem.question_text}
              />
              <CardBody>
                <ApprovalActions
                  item={activeItem}
                  onApprove={(id) => approveMutation.mutate(id)}
                  onReject={(id, reason) => rejectMutation.mutate({ id, reason })}
                  onReevaluate={(id) => reevaluateMutation.mutate(id)}
                />
              </CardBody>
            </Card>
          </div>

          {/* Column 3: Supporting Evidence */}
          <div className="lg:col-span-4 lg:sticky lg:top-[84px] lg:self-start">
            <EvidenceViewer evidence={activeItem.evidence} />
          </div>
        </div>
      )}
    </div>
  );
}
