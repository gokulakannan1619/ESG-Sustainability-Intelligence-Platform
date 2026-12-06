import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ColumnDef } from '@tanstack/react-table';
import { describe, expect, it, vi } from 'vitest';
import {
  Button,
  ConfirmDialog,
  DataTable,
  EmptyState,
  ErrorState,
  StatusBadge,
} from '@/components/common';
import { ToastProvider } from '@/contexts/ToastContext';
import { useToast } from '@/hooks/useToast';

interface SampleRow {
  id: string;
  name: string;
}

const columns: ColumnDef<SampleRow, unknown>[] = [
  { accessorKey: 'id', header: 'ID' },
  { accessorKey: 'name', header: 'Name' },
];

function ToastTrigger() {
  const { notify } = useToast();
  return (
    <Button onClick={() => notify({ type: 'success', title: 'Saved Record' })}>
      Trigger Toast
    </Button>
  );
}

describe('Reusable Common Design System Components', () => {
  it('renders StatusBadge with semantic label', () => {
    render(<StatusBadge label="Approved" />);
    expect(screen.getByText('Approved')).toBeInTheDocument();
  });

  it('renders DataTable rows and paginates when exceeding page size', async () => {
    const user = userEvent.setup();
    const rows: SampleRow[] = Array.from({ length: 12 }, (_, idx) => ({
      id: `R-${idx + 1}`,
      name: `Metric ${idx + 1}`,
    }));

    render(<DataTable data={rows} columns={columns} initialPageSize={10} />);
    expect(screen.getByText('Metric 1')).toBeInTheDocument();
    expect(screen.queryByText('Metric 11')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /next/i }));
    expect(screen.getByText('Metric 11')).toBeInTheDocument();
  });

  it('renders EmptyState when DataTable data is empty', () => {
    render(
      <DataTable
        data={[]}
        columns={columns}
        emptyTitle="No metrics"
        emptyDescription="Upload a file to begin."
      />
    );
    expect(screen.getByText('No metrics')).toBeInTheDocument();
  });

  it('triggers ErrorState retry and ConfirmDialog actions', async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    const onConfirm = vi.fn();
    const onCancel = vi.fn();

    render(
      <>
        <ErrorState message="Backend offline" onRetry={onRetry} />
        <EmptyState title="Empty Box" description="Nothing here" />
        <ConfirmDialog
          open
          title="Delete File?"
          description="Cannot be undone."
          onConfirm={onConfirm}
          onCancel={onCancel}
        />
      </>
    );

    await user.click(screen.getByRole('button', { name: /retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole('button', { name: /confirm/i }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it('displays and dismisses Toast notifications', async () => {
    const user = userEvent.setup();
    render(
      <ToastProvider>
        <ToastTrigger />
      </ToastProvider>
    );

    await user.click(screen.getByRole('button', { name: /trigger toast/i }));
    expect(screen.getByText('Saved Record')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /dismiss notification/i }));
    expect(screen.queryByText('Saved Record')).not.toBeInTheDocument();
  });
});
