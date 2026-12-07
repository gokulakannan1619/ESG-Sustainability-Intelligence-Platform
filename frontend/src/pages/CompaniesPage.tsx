import { useCallback, useMemo, useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Building2, Edit2, Plus, X } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import {
  BackendNotice,
  Button,
  Card,
  CardBody,
  CardHeader,
  DataTable,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { SUPPORTED_FRAMEWORKS } from '@/constants/frameworks';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { aiOperationsService, companiesService } from '@/services/esgServices';
import type { Company } from '@/types/esg';

const companySchema = z.object({
  name: z.string().min(2, 'Company name is required'),
  industry: z.string().min(2, 'Industry is required'),
  location: z.string().min(2, 'Location is required'),
  reporting_period: z.string().min(4, 'Reporting period is required'),
  frameworks: z.array(z.string()).min(1, 'Select at least one ESG framework'),
  description: z.string().optional(),
});

type CompanyFormValues = z.infer<typeof companySchema>;

export function CompaniesPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const { setSelectedCompanyId, reportingYear } = useWorkspace();
  const [formOpen, setFormOpen] = useState(false);
  const [editingCompany, setEditingCompany] = useState<Company | null>(null);
  const [selectedProfile, setSelectedProfile] = useState<Company | null>(null);

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['companies'],
    queryFn: companiesService.list,
    retry: false,
  });

  const {
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    formState: { errors },
  } = useForm<CompanyFormValues>({
    resolver: zodResolver(companySchema),
    defaultValues: {
      name: '',
      industry: '',
      location: '',
      reporting_period: 'FY 2025',
      frameworks: ['GRI'],
      description: '',
    },
  });

  const selectedFrameworks = watch('frameworks');

  const mutation = useMutation({
    mutationFn: (values: CompanyFormValues) =>
      editingCompany
        ? companiesService.update(editingCompany.id, values)
        : companiesService.create(values),
    onSuccess: (saved) => {
      void queryClient.invalidateQueries({ queryKey: ['companies'] });
      if (!editingCompany && saved?.id) {
        setSelectedCompanyId(saved.id);
        void aiOperationsService
          .startWorkflow({
            company_id: saved.id,
            objective: `Initial 12-agent ESG intelligence assessment for ${saved.name}`,
            reporting_year: reportingYear,
            source_urls: [],
            report_format: 'PDF',
          })
          .then(() => {
            void queryClient.invalidateQueries({ queryKey: ['workflows'] });
            void queryClient.invalidateQueries({ queryKey: ['agents'] });
          })
          .catch(() => undefined);
      }
      notify({
        type: 'success',
        title: editingCompany ? 'Company Updated' : 'Company Created & 12-Agent Pipeline Started',
      });
      setFormOpen(false);
      setEditingCompany(null);
      reset();
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Save Failed', description: err.message });
    },
  });

  const openCreate = () => {
    setEditingCompany(null);
    reset({
      name: '',
      industry: '',
      location: '',
      reporting_period: 'FY 2025',
      frameworks: ['GRI'],
      description: '',
    });
    setFormOpen(true);
  };

  const openEdit = useCallback(
    (company: Company) => {
      setEditingCompany(company);
      reset({
        name: company.name,
        industry: company.industry,
        location: company.location,
        reporting_period: company.reporting_period,
        frameworks: company.frameworks,
        description: company.description ?? '',
      });
      setFormOpen(true);
    },
    [reset]
  );

  const toggleFramework = (fwId: string) => {
    const next = selectedFrameworks.includes(fwId)
      ? selectedFrameworks.filter((f) => f !== fwId)
      : [...selectedFrameworks, fwId];
    setValue('frameworks', next, { shouldValidate: true });
  };

  const columns = useMemo<ColumnDef<Company, unknown>[]>(
    () => [
      { accessorKey: 'name', header: 'Company Name' },
      { accessorKey: 'industry', header: 'Industry' },
      { accessorKey: 'location', header: 'Headquarters' },
      { accessorKey: 'reporting_period', header: 'Reporting Period' },
      {
        accessorKey: 'frameworks',
        header: 'Frameworks',
        cell: ({ row }) => (
          <div className="flex flex-wrap gap-1">
            {row.original.frameworks.map((fw) => (
              <StatusBadge key={fw} label={fw} tone="teal" dot={false} />
            ))}
          </div>
        ),
      },
      {
        id: 'actions',
        header: 'Actions',
        cell: ({ row }) => (
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setSelectedProfile(row.original)}
            >
              Profile
            </Button>
            <Button
              size="sm"
              variant="outline"
              icon={<Edit2 className="h-3.5 w-3.5" />}
              onClick={() => openEdit(row.original)}
            >
              Edit
            </Button>
          </div>
        ),
      },
    ],
    [openEdit]
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="02. Company Management"
        description="Configure corporate entities, industries, reporting boundaries, and applicable ESG frameworks."
        actions={
          <Button icon={<Plus className="h-4 w-4" />} onClick={openCreate}>
            Add Company
          </Button>
        }
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      {formOpen ? (
        <Card>
          <CardHeader
            title={editingCompany ? `Edit ${editingCompany.name}` : 'Create New Company'}
            action={
              <button
                type="button"
                aria-label="Close company form"
                onClick={() => setFormOpen(false)}
                className="rounded p-1 text-text-secondary hover:bg-workspace"
              >
                <X className="h-4 w-4" />
              </button>
            }
          />
          <CardBody>
            <form
              onSubmit={handleSubmit((values) => mutation.mutate(values))}
              className="grid grid-cols-1 gap-4 md:grid-cols-2"
            >
              <div>
                <label className="block text-xs font-medium text-text-main">Company Name</label>
                <input
                  {...register('name')}
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
                {errors.name ? (
                  <p className="mt-1 text-xs text-danger">{errors.name.message}</p>
                ) : null}
              </div>

              <div>
                <label className="block text-xs font-medium text-text-main">Industry</label>
                <input
                  {...register('industry')}
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
                {errors.industry ? (
                  <p className="mt-1 text-xs text-danger">{errors.industry.message}</p>
                ) : null}
              </div>

              <div>
                <label className="block text-xs font-medium text-text-main">Location</label>
                <input
                  {...register('location')}
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
                {errors.location ? (
                  <p className="mt-1 text-xs text-danger">{errors.location.message}</p>
                ) : null}
              </div>

              <div>
                <label className="block text-xs font-medium text-text-main">Reporting Period</label>
                <input
                  {...register('reporting_period')}
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
                {errors.reporting_period ? (
                  <p className="mt-1 text-xs text-danger">{errors.reporting_period.message}</p>
                ) : null}
              </div>

              <div className="md:col-span-2">
                <label className="block text-xs font-medium text-text-main">
                  Selected ESG Frameworks
                </label>
                <div className="mt-1.5 flex flex-wrap gap-2">
                  {SUPPORTED_FRAMEWORKS.map((fw) => {
                    const checked = selectedFrameworks.includes(fw.id);
                    return (
                      <button
                        key={fw.id}
                        type="button"
                        onClick={() => toggleFramework(fw.id)}
                        className={
                          checked
                            ? 'rounded-lg border border-primary bg-primary-light px-3 py-1.5 text-xs font-medium text-primary'
                            : 'rounded-lg border border-border bg-card px-3 py-1.5 text-xs text-text-secondary'
                        }
                      >
                        {fw.id}
                      </button>
                    );
                  })}
                </div>
                {errors.frameworks ? (
                  <p className="mt-1 text-xs text-danger">{errors.frameworks.message}</p>
                ) : null}
              </div>

              <div className="md:col-span-2 flex justify-end gap-2">
                <Button variant="outline" onClick={() => setFormOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" loading={mutation.isPending}>
                  {editingCompany ? 'Update Company' : 'Create Company'}
                </Button>
              </div>
            </form>
          </CardBody>
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className={selectedProfile ? 'lg:col-span-2' : 'lg:col-span-3'}>
          <DataTable
            data={data}
            columns={columns}
            isLoading={isLoading}
            emptyTitle="No Companies Registered"
            emptyDescription="Create a corporate entity to organize facilities, documents, questionnaires, and compliance."
          />
        </div>

        {selectedProfile ? (
          <Card>
            <CardHeader
              title={selectedProfile.name}
              subtitle={selectedProfile.industry}
              action={<Building2 className="h-4 w-4 text-primary" />}
            />
            <CardBody className="space-y-2 text-xs text-text-secondary">
              <p>
                <strong className="text-text-main">Location:</strong> {selectedProfile.location}
              </p>
              <p>
                <strong className="text-text-main">Reporting Period:</strong>{' '}
                {selectedProfile.reporting_period}
              </p>
              <p>
                <strong className="text-text-main">Frameworks:</strong>{' '}
                {selectedProfile.frameworks.join(', ')}
              </p>
              {selectedProfile.description ? <p>{selectedProfile.description}</p> : null}
            </CardBody>
          </Card>
        ) : null}
      </div>
    </div>
  );
}
