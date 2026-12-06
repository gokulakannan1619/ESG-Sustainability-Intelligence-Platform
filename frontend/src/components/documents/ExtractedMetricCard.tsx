import { ArrowUpRight } from 'lucide-react';
import { Card, CardBody, StatusBadge } from '@/components/common';
import type { ExtractedMetric } from '@/types/esg';

interface ExtractedMetricCardProps {
  metric: ExtractedMetric;
  onFocusAnchor?: (anchor: string) => void;
}

export function ExtractedMetricCard({ metric, onFocusAnchor }: ExtractedMetricCardProps) {
  const anchor =
    metric.page_number != null
      ? `Page ${metric.page_number}${metric.paragraph_ref ? ` · ${metric.paragraph_ref}` : ''}`
      : metric.excel_sheet
        ? `${metric.excel_sheet}!${metric.cell_ref ?? ''}`
        : metric.paragraph_ref ?? 'Source Document';

  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-text-secondary">{metric.category}</p>
          <h4 className="text-sm font-semibold text-text-main">{metric.metric_name}</h4>
        </div>
        <StatusBadge
          label={
            metric.confidence !== null
              ? `Conf: ${(metric.confidence * 100).toFixed(0)}%`
              : 'Unscored'
          }
          tone="teal"
        />
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 rounded-lg bg-workspace/70 p-2.5 text-xs">
        <div>
          <span className="text-text-secondary">Original:</span>{' '}
          <strong className="text-text-main">
            {metric.original_value} {metric.original_unit}
          </strong>
        </div>
        <div>
          <span className="text-text-secondary">Normalized:</span>{' '}
          <strong className="text-primary">
            {metric.normalized_value} {metric.normalized_unit}
          </strong>
        </div>
        <div>
          <span className="text-text-secondary">Year:</span> {metric.reporting_year}
        </div>
        <div>
          <span className="text-text-secondary">Facility:</span>{' '}
          {metric.facility_name ?? 'Corporate'}
        </div>
      </div>

      <CardBody className="p-0 pt-3 flex items-center justify-between text-xs">
        <span className="text-text-secondary truncate">
          {metric.document_name} · {anchor}
        </span>
        {onFocusAnchor ? (
          <button
            type="button"
            onClick={() => onFocusAnchor(anchor)}
            className="inline-flex items-center gap-1 font-medium text-primary hover:underline shrink-0"
          >
            Jump <ArrowUpRight className="h-3.5 w-3.5" />
          </button>
        ) : null}
      </CardBody>
    </Card>
  );
}
