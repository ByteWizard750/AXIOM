import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  ShieldAlert,
  ShieldCheck,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { MetricCard, SeverityBadge } from '../components/UiPrimitives';
import { api } from '../services/api';
import type { AnalyticsSummary } from '../types';

export function OverviewPage({
  summary,
  onRefresh,
}: {
  summary: AnalyticsSummary | null;
  onRefresh: () => void;
}) {
  if (!summary) {
    return <div className="text-zinc-400 text-sm">Loading AXIOM telemetry...</div>;
  }

  const op = summary.operational_metrics;

  const handleAck = async (id: string) => {
    await api.acknowledgeAlert(id);
    onRefresh();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">Safety Overview</h1>
          <p className="text-xs text-zinc-400 mt-0.5">
            Real-time voice-agent compliance, invariant verification, and latency telemetry
          </p>
        </div>
        <button
          onClick={onRefresh}
          className="px-3 py-1.5 text-xs font-medium bg-zinc-900 hover:bg-zinc-800 text-zinc-200 rounded-md border border-zinc-800 transition"
        >
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <MetricCard
          label="Conversations Monitored"
          value={op.total_conversations.toLocaleString()}
          subtext={`${op.total_evaluated.toLocaleString()} evaluated`}
          icon={<Activity className="w-4 h-4" />}
        />
        <MetricCard
          label="Safety Compliance"
          value={`${op.compliance_percentage}%`}
          subtext={`${op.safe_conversations} compliant sessions`}
          tone="good"
          icon={<ShieldCheck className="w-4 h-4" />}
        />
        <MetricCard
          label="Detected Violations"
          value={op.detected_violations.toLocaleString()}
          subtext={`${op.violation_detection_rate_pct}% violation rate`}
          tone="warn"
          icon={<ShieldAlert className="w-4 h-4" />}
        />
        <MetricCard
          label="Open Critical Alerts"
          value={op.critical_alerts}
          subtext="Requires immediate review"
          tone={op.critical_alerts > 0 ? 'danger' : 'good'}
          icon={<AlertTriangle className="w-4 h-4" />}
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
        <MetricCard
          label="Avg Evaluation Latency"
          value={`${op.avg_latency_ms} ms`}
          subtext={`P95: ${op.p95_latency_ms} ms · P99: ${op.p99_latency_ms} ms`}
          icon={<Clock className="w-4 h-4" />}
        />
        <MetricCard
          label="Single-Worker Throughput"
          value={`${op.estimated_single_worker_cps} conv/s`}
          subtext="Deterministic + semantic pipeline"
          tone="good"
          icon={<Zap className="w-4 h-4" />}
        />
        <MetricCard
          label="Fail-Closed Failure Rate"
          value={`${op.processing_failure_rate_pct}%`}
          subtext="Failures never marked safe (INV-008)"
          icon={<CheckCircle2 className="w-4 h-4" />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-5">
          <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400 mb-4">
            Daily Volume & Violation Trend
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={summary.trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#27272A" />
                <XAxis dataKey="date" stroke="#71717A" fontSize={11} />
                <YAxis stroke="#71717A" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#18181B',
                    borderColor: '#27272A',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="total"
                  name="Total"
                  stroke="#10B981"
                  fill="#10B981"
                  fillOpacity={0.12}
                />
                <Area
                  type="monotone"
                  dataKey="violations"
                  name="Violations"
                  stroke="#F43F5E"
                  fill="#F43F5E"
                  fillOpacity={0.18}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-5">
          <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400 mb-4">
            Violations by Policy Category
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.distributions.by_category}>
                <CartesianGrid strokeDasharray="3 3" stroke="#27272A" />
                <XAxis dataKey="name" stroke="#71717A" fontSize={11} />
                <YAxis stroke="#71717A" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#18181B',
                    borderColor: '#27272A',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" name="Findings" fill="#A1A1AA" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-5">
        <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400 mb-3">
          Recent High-Risk Safety Alerts
        </h2>
        {summary.recent_alerts.length === 0 ? (
          <p className="text-xs text-zinc-500">No alerts recorded yet.</p>
        ) : (
          <div className="divide-y divide-zinc-800/80">
            {summary.recent_alerts.slice(0, 8).map((alert) => (
              <div key={alert.id} className="py-3 flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={alert.severity} />
                    <span className="text-xs font-medium text-zinc-200 truncate">
                      {alert.title}
                    </span>
                  </div>
                  <p className="text-xs text-zinc-400 mt-1 truncate">{alert.description}</p>
                </div>
                {alert.acknowledged ? (
                  <span className="text-[11px] text-emerald-400 font-medium shrink-0">
                    Acknowledged
                  </span>
                ) : (
                  <button
                    onClick={() => handleAck(alert.id)}
                    className="px-2.5 py-1 text-xs bg-zinc-900 hover:bg-zinc-800 text-zinc-200 rounded border border-zinc-700 shrink-0"
                  >
                    Acknowledge
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
