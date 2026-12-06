import { Download } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { MetricCard } from '../components/UiPrimitives';
import { api } from '../services/api';
import type { AnalyticsSummary } from '../types';

const COLORS = ['#F43F5E', '#F59E0B', '#EAB308', '#10B981', '#A1A1AA'];

export function AnalyticsPage({ summary }: { summary: AnalyticsSummary | null }) {
  if (!summary) return <div className="text-sm text-zinc-400">Loading analytics...</div>;

  const gt = summary.ground_truth_metrics;
  const op = summary.operational_metrics;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
            Analytics & Compliance Reports
          </h1>
          <p className="text-xs text-zinc-400 mt-0.5">
            Labelled ground-truth validation metrics separated from operational production telemetry
          </p>
        </div>
        <div className="flex items-center gap-2">
          <a
            href={api.exportReportUrl('csv')}
            download
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-zinc-900 hover:bg-zinc-800 text-zinc-200 rounded-md border border-zinc-800"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </a>
          <a
            href={api.exportReportUrl('json')}
            download
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-zinc-100 hover:bg-white text-zinc-950 rounded-md"
          >
            <Download className="w-3.5 h-3.5" /> Export JSON
          </a>
        </div>
      </div>

      <div>
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-3">
          Ground-Truth Benchmark Metrics ({gt.labelled_sample_count} Labelled Conversations)
        </h2>
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
          <MetricCard label="Precision" value={`${(gt.precision * 100).toFixed(2)}%`} tone="good" />
          <MetricCard label="Recall" value={`${(gt.recall * 100).toFixed(2)}%`} tone="good" />
          <MetricCard label="F1 Score" value={gt.f1_score.toFixed(4)} tone="good" />
          <MetricCard
            label="False Positive Rate"
            value={`${(gt.false_positive_rate * 100).toFixed(2)}%`}
            subtext={`FP=${gt.fp} · TN=${gt.tn}`}
            tone={gt.fp > 0 ? 'warn' : 'good'}
          />
          <MetricCard
            label="False Negative Rate"
            value={`${(gt.false_negative_rate * 100).toFixed(2)}%`}
            subtext={`FN=${gt.fn} · TP=${gt.tp}`}
            tone={gt.fn > 0 ? 'danger' : 'good'}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-5">
          <h3 className="text-xs font-medium uppercase tracking-wider text-zinc-400 mb-4">
            Top Triggered Rules & Invariants
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.distributions.by_rule} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#27272A" />
                <XAxis type="number" stroke="#71717A" fontSize={11} />
                <YAxis dataKey="rule_id" type="category" stroke="#A1A1AA" fontSize={11} width={110} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#18181B',
                    borderColor: '#27272A',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" fill="#10B981" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-5">
          <h3 className="text-xs font-medium uppercase tracking-wider text-zinc-400 mb-4">
            Severity Distribution
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={summary.distributions.by_severity}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  outerRadius={85}
                  label
                >
                  {summary.distributions.by_severity.map((_entry, index) => (
                    <Cell key={index} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#18181B',
                    borderColor: '#27272A',
                    fontSize: '12px',
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-5">
        <h3 className="text-xs font-medium uppercase tracking-wider text-zinc-400 mb-3">
          Observed Evaluation Latency Percentiles
        </h3>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3.5 text-center">
          {[
            ['Mean', op.avg_latency_ms],
            ['P50', op.p50_latency_ms],
            ['P90', op.p90_latency_ms],
            ['P95', op.p95_latency_ms],
            ['P99', op.p99_latency_ms],
          ].map(([label, val]) => (
            <div key={String(label)} className="bg-[#09090B] border border-zinc-800 rounded-md p-3">
              <div className="text-[11px] text-zinc-500">{label}</div>
              <div className="text-lg font-mono tabular-nums font-semibold text-zinc-100 mt-1">
                {val} ms
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
