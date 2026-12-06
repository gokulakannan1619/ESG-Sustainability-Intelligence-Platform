import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Droplets } from 'lucide-react';
import { Card, CardBody, CardHeader, EmptyState } from '@/components/common';

interface ResourceTrendDatum {
  month: string;
  energy_mwh: number;
  water_m3: number;
  waste_tons: number;
}

interface ResourceConsumptionChartProps {
  data: ResourceTrendDatum[];
}

export function ResourceConsumptionChart({ data }: ResourceConsumptionChartProps) {
  return (
    <Card>
      <CardHeader
        title="Energy, Water & Waste Consumption"
        subtitle="Normalized facility resource metrics (MWh, m³, metric tons)"
      />
      <CardBody>
        {data.length === 0 ? (
          <EmptyState
            icon={<Droplets className="h-5 w-5" />}
            title="No Resource Metrics Extracted"
            description="Upload utility invoices or sustainability workbooks to track energy, water, and waste."
          />
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 12, fill: '#64748B' }} />
                <Tooltip />
                <Legend />
                <Area
                  type="monotone"
                  dataKey="energy_mwh"
                  name="Energy (MWh)"
                  stroke="#0F766E"
                  fill="#CCFBF1"
                />
                <Area
                  type="monotone"
                  dataKey="water_m3"
                  name="Water (m³)"
                  stroke="#2563EB"
                  fill="#DBEAFE"
                />
                <Area
                  type="monotone"
                  dataKey="waste_tons"
                  name="Waste (tons)"
                  stroke="#D97706"
                  fill="#FEF3C7"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardBody>
    </Card>
  );
}
