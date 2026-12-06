import { useMemo, useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Plus, X } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import {
  BackendNotice,
  Button,
  Card,
  CardBody,
  CardHeader,
  DataTable,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { facilitiesService } from '@/services/esgServices';
import type { Facility } from '@/types/esg';

const facilitySchema = z.object({
  name: z.string().min(2, 'Facility name is required'),
  location: z.string().min(2, 'Factory location is required'),
  facility_type: z.string().min(2, 'Facility type is required'),
  production_info: z.string().min(2, 'Production info is required'),
  reporting_boundary: z.string().min(2, 'Reporting boundary is required'),
});

type FacilityFormValues = z.infer<typeof facilitySchema>;

export function FacilitiesPage() {
  const { selectedCompanyId, selectedCompany } = useWorkspace();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [formOpen, setFormOpen] = useState(false);

  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['facilities', selectedCompanyId],
    queryFn: () => facilitiesService.list(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FacilityFormValues>({
    resolver: zodResolver(facilitySchema),
    defaultValues: {
      name: '',
      location: '',
      facility_type: 'Manufacturing Plant',
      production_info: '',
      reporting_boundary: 'Operational Control',
    },
  });

  const createMutation = useMutation({
    mutationFn: (values: FacilityFormValues) =>
      facilitiesService.create({
        company_id: selectedCompanyId,
        ...values,
        energy_mwh: null,
        water_m3: null,
        emissions_tco2e: null,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['facilities'] });
      notify({ type: 'success', title: 'Facility Created' });
      setFormOpen(false);
      reset();
    },
    onError: (err: Error) => {
      notify({ type: 'error', title: 'Failed to Create Facility', description: err.message });
    },
  });

  const columns = useMemo<ColumnDef<Facility, unknown>[]>(
    () => [
      { accessorKey: 'name', header: 'Facility' },
      { accessorKey: 'location', header: 'Location' },
      { accessorKey: 'facility_type', header: 'Type' },
      { accessorKey: 'reporting_boundary', header: 'Boundary' },
      {
        accessorKey: 'energy_mwh',
        header: 'Energy (MWh)',
        cell: ({ row }) => row.original.energy_mwh ?? '—',
      },
      {
        accessorKey: 'water_m3',
        header: 'Water (m³)',
        cell: ({ row }) => row.original.water_m3 ?? '—',
      },
      {
        accessorKey: 'emissions_tco2e',
        header: 'Emissions (tCO2e)',
        cell: ({ row }) => row.original.emissions_tco2e ?? '—',
      },
    ],
    []
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="03. Facility Management"
        description={`Sites and operational boundaries for ${selectedCompany?.name ?? 'selected company'}`}
        actions={
          <Button icon={<Plus className="h-4 w-4" />} onClick={() => setFormOpen(true)}>
            Add Facility
          </Button>
        }
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      {formOpen ? (
        <Card>
          <CardHeader
            title="Register Facility"
            action={
              <button
                type="button"
                aria-label="Close facility form"
                onClick={() => setFormOpen(false)}
                className="rounded p-1 text-text-secondary hover:bg-workspace"
              >
                <X className="h-4 w-4" />
              </button>
            }
          />
          <CardBody>
            <form
              onSubmit={handleSubmit((v) => createMutation.mutate(v))}
              className="grid grid-cols-1 gap-4 md:grid-cols-2"
            >
              <div>
                <label className="block text-xs font-medium text-text-main">Facility Name</label>
                <input
                  {...register('name')}
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
                {errors.name ? (
                  <p className="mt-1 text-xs text-danger">{errors.name.message}</p>
                ) : null}
              </div>
              <div>
                <label className="block text-xs font-medium text-text-main">Factory Location</label>
                <input
                  {...register('location')}
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
                {errors.location ? (
                  <p className="mt-1 text-xs text-danger">{errors.location.message}</p>
                ) : null}
              </div>
              <div>
                <label className="block text-xs font-medium text-text-main">Facility Type</label>
                <input
                  {...register('facility_type')}
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-text-main">
                  Reporting Boundary
                </label>
                <input
                  {...register('reporting_boundary')}
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-xs font-medium text-text-main">
                  Production Information
                </label>
                <input
                  {...register('production_info')}
                  placeholder="e.g., 45,000 metric tons/year steel fabrication"
                  className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
                />
              </div>
              <div className="md:col-span-2 flex justify-end gap-2">
                <Button variant="outline" onClick={() => setFormOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" loading={createMutation.isPending}>
                  Save Facility
                </Button>
              </div>
            </form>
          </CardBody>
        </Card>
      ) : null}

      <DataTable
        data={data}
        columns={columns}
        isLoading={isLoading}
        emptyTitle="No Facilities Registered"
        emptyDescription="Add manufacturing plants, offices, or warehouses to track site-level energy, water, and emissions."
      />
    </div>
  );
}
