import { useEffect, useState } from 'react';
import { Cpu, Database, Layers, RefreshCw } from 'lucide-react';
import { MetricCard } from '../components/UiPrimitives';
import { api } from '../services/api';
import type { SystemHealth } from '../types';

export function SystemHealthPage() {
  const [health, setHealth] = useState<SystemHealth | null>(null);

  const load = async () => {
    const data = await api.getSystemHealth();
    setHealth(data);
  };

  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(), 5000);
    return () => clearInterval(timer);
  }, []);

  if (!health) return <div className="text-sm text-zinc-400">Loading system telemetry...</div>;

  const queuePct = Math.min(100, Math.round((health.queue.depth / health.queue.max_size) * 100));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
            System Health & Queue Telemetry
          </h1>
          <p className="text-xs text-zinc-400 mt-0.5">
            Live worker pool status, bounded queue backpressure, database metrics, and resource usage
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs bg-zinc-900 hover:bg-zinc-800 text-zinc-200 rounded-md border border-zinc-800"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <MetricCard
          label="Engine Status"
          value={health.status.toUpperCase()}
          subtext={`Workers running: ${health.queue.running ? 'YES' : 'NO'}`}
          tone="good"
          icon={<Layers className="w-4 h-4" />}
        />
        <MetricCard
          label="Queue Depth"
          value={`${health.queue.depth} / ${health.queue.max_size}`}
          subtext={`${queuePct}% capacity · ${health.queue.worker_concurrency} workers`}
        />
        <MetricCard
          label="Persisted Evaluations"
          value={health.database.total_evaluations.toLocaleString()}
          subtext={`Avg latency: ${health.database.avg_latency_ms} ms`}
          icon={<Database className="w-4 h-4" />}
        />
        <MetricCard
          label="Process Memory / CPU"
          value={`${health.resources.process_memory_mb} MB`}
          subtext={`CPU utilization: ${health.resources.cpu_percent}%`}
          icon={<Cpu className="w-4 h-4" />}
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-5 space-y-3">
          <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400">
            Bounded Queue & Worker Statistics
          </h2>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-1.5 border-b border-zinc-800">
              <span className="text-zinc-400">Enqueued Total</span>
              <span className="font-mono tabular-nums text-zinc-100">{health.queue.enqueued_total}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-zinc-800">
              <span className="text-zinc-400">Async Processed Total</span>
              <span className="font-mono tabular-nums text-emerald-400">{health.queue.processed_total}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-zinc-800">
              <span className="text-zinc-400">Async Failed Total</span>
              <span className="font-mono tabular-nums text-rose-400">{health.queue.failed_total}</span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-zinc-400">Worker Concurrency</span>
              <span className="font-mono tabular-nums text-zinc-100">{health.queue.worker_concurrency}</span>
            </div>
          </div>
        </div>

        <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-5 space-y-3">
          <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400">
            Database & Fail-Closed Reliability
          </h2>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-1.5 border-b border-zinc-800">
              <span className="text-zinc-400">Total Conversations</span>
              <span className="font-mono tabular-nums text-zinc-100">
                {health.database.total_conversations}
              </span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-zinc-800">
              <span className="text-zinc-400">Total Evaluations</span>
              <span className="font-mono tabular-nums text-zinc-100">
                {health.database.total_evaluations}
              </span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-zinc-800">
              <span className="text-zinc-400">Failed Evaluations (INV-008)</span>
              <span className="font-mono tabular-nums text-rose-400">
                {health.database.failed_evaluations}
              </span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-zinc-400">Processing Failure Rate</span>
              <span className="font-mono tabular-nums text-zinc-100">
                {health.database.failure_rate_pct}%
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
