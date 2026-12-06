import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import { ShieldCheck } from 'lucide-react';
import { Card, CardBody, CardHeader, EmptyState } from '@/components/common';

interface DistributionDatum {
  label: string;
  count: number;
}

const CHART_COLORS = ['#0F766E', '#2563EB', '#16A34A', '#D97706', '#DC2626', '#64748B'];

interface ComplianceChartProps {
  esgDistribution: DistributionDatum[];
  complianceDistribution: DistributionDatum[];
}

export function ComplianceChart({
  esgDistribution,
  complianceDistribution,
}: ComplianceChartProps) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader title="ESG Pillar Distribution" subtitle="Extracted metrics across E / S / G" />
        <CardBody>
          {esgDistribution.length === 0 ? (
            <EmptyState
              icon={<ShieldCheck className="h-5 w-5" />}
              title="No Classified ESG Metrics"
              description="Metrics classified by ESGMappingAgent will appear here."
            />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={esgDistribution}
                    dataKey="count"
                    nameKey="label"
                    innerRadius={52}
                    outerRadius={84}
                    paddingAngle={2}
                  >
                    {esgDistribution.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Compliance Disclosure Distribution"
          subtitle="Status across configured frameworks"
        />
        <CardBody>
          {complianceDistribution.length === 0 ? (
            <EmptyState
              icon={<ShieldCheck className="h-5 w-5" />}
              title="No Compliance Assessments"
              description="Run ComplianceAgent to evaluate BRSR, GRI, IFRS S1/S2, ESRS, or GHG Protocol disclosures."
            />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={complianceDistribution}
                    dataKey="count"
                    nameKey="label"
                    innerRadius={52}
                    outerRadius={84}
                    paddingAngle={2}
                  >
                    {complianceDistribution.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
