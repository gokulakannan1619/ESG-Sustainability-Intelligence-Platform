import { Card, CardBody, CardHeader, EmptyState } from '@/components/common';
import type { ExtractedMetric } from '@/types/esg';
import { ExtractedMetricCard } from './ExtractedMetricCard';

interface EvidencePanelProps {
  metrics: ExtractedMetric[];
  onFocusAnchor?: (anchor: string) => void;
}

export function EvidencePanel({ metrics, onFocusAnchor }: EvidencePanelProps) {
  return (
    <Card className="h-full">
      <CardHeader
        title="Extracted ESG Metrics & Anchors"
        subtitle="Original values, normalized units, and exact page/cell traceability"
      />
      <CardBody className="space-y-3">
        {metrics.length === 0 ? (
          <EmptyState
            title="No Extracted Metrics"
            description="Extracted metrics with page, paragraph, sheet, and cell references will appear here."
          />
        ) : (
          metrics.map((metric) => (
            <ExtractedMetricCard
              key={metric.id}
              metric={metric}
              onFocusAnchor={onFocusAnchor}
            />
          ))
        )}
      </CardBody>
    </Card>
  );
}
