import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import { Card, CardBody, CardHeader, EmptyState } from '@/components/common';

interface ScopeDatum {
  scope: string;
  tco2e: number;
}

interface MonthlyEmissionDatum {
  month: string;
  scope1: number;
  scope2: number;
  scope3: number;
}

interface EmissionsChartProps {
  scopeData: ScopeDatum[];
  monthlyData: MonthlyEmissionDatum[];
}

export function EmissionsChart({ scopeData, monthlyData }: EmissionsChartProps) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader
          title="Scope 1, 2 & 3 Emissions"
          subtitle="Deterministic tCO2e totals from verified calculation ledger"
        />
        <CardBody>
          {scopeData.length === 0 ? (
            <EmptyState
              icon={<BarChart3 className="h-5 w-5" />}
              title="No Emissions Calculated"
              description="Run the Carbon Calculator or process energy/fuel documents to populate Scope 1–3 emissions."
            />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={scopeData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="scope" tick={{ fontSize: 12, fill: '#64748B' }} />
                  <YAxis tick={{ fontSize: 12, fill: '#64748B' }} />
                  <Tooltip />
                  <Bar dataKey="tco2e" name="tCO2e" fill="#0F766E" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Monthly Emissions Trend"
          subtitle="Scope 1, 2, and 3 monthly trajectory"
        />
        <CardBody>
          {monthlyData.length === 0 ? (
            <EmptyState
              icon={<BarChart3 className="h-5 w-5" />}
              title="No Monthly Trend Data"
              description="Monthly trend points populate once timestamped emissions calculations exist."
            />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={monthlyData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#64748B' }} />
                  <YAxis tick={{ fontSize: 12, fill: '#64748B' }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="scope1" name="Scope 1" stroke="#0F766E" strokeWidth={2} />
                  <Line type="monotone" dataKey="scope2" name="Scope 2" stroke="#2563EB" strokeWidth={2} />
                  <Line type="monotone" dataKey="scope3" name="Scope 3" stroke="#D97706" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
