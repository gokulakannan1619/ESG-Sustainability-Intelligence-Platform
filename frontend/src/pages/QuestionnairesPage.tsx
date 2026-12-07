import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileSpreadsheet, Plus, Upload } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import {
  BackendNotice,
  Button,
  Card,
  CardBody,
  CardHeader,
  FilterDropdown,
  SearchInput,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { QuestionnaireTable } from '@/components/questionnaires';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { questionnairesService } from '@/services/esgServices';

export function QuestionnairesPage() {
  const {
    companies,
    companiesError,
    companiesLoading,
    refreshCompanies,
    selectedCompanyId,
    reportingYear,
  } = useWorkspace();
  const { notify } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState('');
  const [yearFilter, setYearFilter] = useState('');
  const [newTitle, setNewTitle] = useState('');
  const [createOpen, setCreateOpen] = useState(false);

  const {
    data = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['questionnaires', selectedCompanyId],
    queryFn: () => questionnairesService.list(selectedCompanyId),
    refetchInterval: 5000,
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      questionnairesService.create({
        company_id: selectedCompanyId,
        title: newTitle.trim(),
        reporting_year: reportingYear,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['questionnaires'] });
      notify({ type: 'success', title: 'Questionnaire Created' });
      setNewTitle('');
      setCreateOpen(false);
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Creation Failed', description: err.message });
    },
  });

  const importMutation = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('company_id', selectedCompanyId);
      fd.append('reporting_year', String(reportingYear));
      return questionnairesService.importFile(fd);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['questionnaires'] });
      notify({ type: 'success', title: 'Questionnaire Imported & Semantically Mapped' });
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Import Failed', description: err.message });
    },
  });

  const autoFillMutation = useMutation({
    mutationFn: (id: string) => questionnairesService.autoFill(id),
    onSuccess: (res) => {
      notify({
        type: 'info',
        title: 'Auto-Fill Workflow Started',
        description: `Workflow ID: ${res.workflow_id}`,
      });
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Auto-Fill Failed', description: err.message });
    },
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return data.filter((item) => {
      const matchesSearch = !q || item.title.toLowerCase().includes(q);
      const matchesYear = !yearFilter || String(item.reporting_year) === yearFilter;
      return matchesSearch && matchesYear;
    });
  }, [data, search, yearFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="06. Questionnaire Management"
        description="Create or import CSV/Excel ESG questionnaires (300–1,000+ questions) with semantic mapping and bulk auto-fill."
        actions={
          <>
            <label className="cursor-pointer">
              <input
                type="file"
                accept=".csv,.xlsx,.xls"
                className="hidden"
                disabled={!selectedCompanyId || importMutation.isPending}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) importMutation.mutate(file);
                }}
              />
              <span className="inline-flex h-9 items-center gap-2 rounded-lg border border-border bg-card px-4 text-sm font-medium text-text-main hover:bg-workspace">
                <Upload className="h-4 w-4" />
                Import CSV / Excel
              </span>
            </label>
            <Button
              icon={<Plus className="h-4 w-4" />}
              disabled={!selectedCompanyId}
              onClick={() => setCreateOpen((p) => !p)}
            >
              New Questionnaire
            </Button>
          </>
        }
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}
      {companiesError ? (
        <BackendNotice
          message="Unable to load companies from the backend. Retry before importing a questionnaire."
          onRetry={refreshCompanies}
        />
      ) : null}
      {!companiesLoading && !companiesError && companies.length === 0 ? (
        <p role="status" className="text-sm text-text-secondary">
          Create a company before importing a questionnaire.{' '}
          <Link to="/companies" className="font-medium text-primary hover:underline">
            Open Company Management
          </Link>
        </p>
      ) : null}

      {createOpen ? (
        <Card>
          <CardHeader
            title="Create Questionnaire"
            subtitle={`Company ID: ${selectedCompanyId} · FY ${reportingYear}`}
            action={<FileSpreadsheet className="h-4 w-4 text-primary" />}
          />
          <CardBody className="flex flex-wrap items-center gap-3">
            <input
              type="text"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="e.g., CDP Climate Change 2025 Disclosure"
              className="h-9 flex-1 min-w-[240px] rounded-lg border border-border px-3 text-sm"
            />
            <Button
              disabled={!newTitle.trim() || !selectedCompanyId}
              loading={createMutation.isPending}
              onClick={() => createMutation.mutate()}
            >
              Create
            </Button>
          </CardBody>
        </Card>
      ) : null}

      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Search questionnaires..."
          className="w-72"
        />
        <FilterDropdown
          ariaLabel="Filter by reporting year"
          value={yearFilter}
          onChange={setYearFilter}
          placeholder="All Years"
          options={[
            { value: '2026', label: '2026' },
            { value: '2025', label: '2025' },
            { value: '2024', label: '2024' },
          ]}
        />
      </div>

      <QuestionnaireTable
        questionnaires={filtered}
        isLoading={isLoading}
        onAutoFill={(id) => autoFillMutation.mutate(id)}
        onOpenReview={(id) => navigate(`/questionnaires/review?qid=${encodeURIComponent(id)}`)}
      />
    </div>
  );
}
