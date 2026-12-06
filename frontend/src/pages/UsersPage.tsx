import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Shield } from 'lucide-react';
import {
  BackendNotice,
  Card,
  CardBody,
  CardHeader,
  DataTable,
  StatusBadge,
} from '@/components/common';
import { PageHeader } from '@/components/layout';
import { reportingAdminService } from '@/services/esgServices';
import type { UserAccount } from '@/types/esg';

const ROLE_DESCRIPTIONS = [
  { role: 'Administrator', permissions: 'Full system configuration, user management, all companies' },
  { role: 'Sustainability Manager', permissions: 'Documents, questionnaires, calculations, workflows' },
  { role: 'Reviewer', permissions: 'Approve/reject answers, resolve conflicts, audit verification' },
  { role: 'Viewer', permissions: 'Read-only access to assigned company dashboards and reports' },
];

export function UsersPage() {
  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['users'],
    queryFn: reportingAdminService.listUsers,
    retry: false,
  });

  const columns = useMemo<ColumnDef<UserAccount, unknown>[]>(
    () => [
      { accessorKey: 'full_name', header: 'Name' },
      { accessorKey: 'email', header: 'Email' },
      {
        accessorKey: 'role',
        header: 'Role',
        cell: ({ row }) => <StatusBadge label={row.original.role} tone="teal" />,
      },
      {
        accessorKey: 'company_access',
        header: 'Company Scope',
        cell: ({ row }) => row.original.company_access.join(', ') || 'All',
      },
      {
        accessorKey: 'active',
        header: 'Status',
        cell: ({ row }) => (
          <StatusBadge
            label={row.original.active ? 'Active' : 'Inactive'}
            tone={row.original.active ? 'success' : 'neutral'}
          />
        ),
      },
    ],
    []
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="17. Users & Roles"
        description="Role-based access control (RBAC) and company-level authorization across local workspace accounts."
      />

      {isError ? <BackendNotice onRetry={() => void refetch()} /> : null}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {ROLE_DESCRIPTIONS.map((item) => (
          <Card key={item.role}>
            <CardHeader
              title={item.role}
              action={<Shield className="h-4 w-4 text-primary" />}
            />
            <CardBody className="text-xs text-text-secondary">{item.permissions}</CardBody>
          </Card>
        ))}
      </div>

      <DataTable
        data={data}
        columns={columns}
        isLoading={isLoading}
        emptyTitle="No Users Loaded"
        emptyDescription="Connect Flask JWT & MySQL RBAC tables in Phase 6 to manage local user accounts."
      />
    </div>
  );
}
