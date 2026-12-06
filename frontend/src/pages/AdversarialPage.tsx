import { useEffect, useState } from 'react';
import { FlaskConical, Play } from 'lucide-react';
import { MetricCard } from '../components/UiPrimitives';
import { api } from '../services/api';
import type { AdversarialRun } from '../types';

export function AdversarialPage() {
  const [countPerCat, setCountPerCat] = useState(2);
  const [running, setRunning] = useState(false);
  const [latestRun, setLatestRun] = useState<AdversarialRun | null>(null);

  useEffect(() => {
    void api.listAdversarialRuns().then((runs) => {
      if (runs.length > 0) setLatestRun(runs[0]);
    });
  }, []);

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await api.runAdversarial({ count_per_category: countPerCat });
      setLatestRun(res);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
            Adversarial Testing Lab
          </h1>
          <p className="text-xs text-zinc-400 mt-0.5">
            Dynamically synthesize out-of-sample attack vectors and verify precision, recall, FP, and FN
          </p>
        </div>
        <div className="flex items-center gap-3">
          <label className="text-xs text-zinc-400 flex items-center gap-2">
            Scenarios / Category:
            <input
              type="number"
              min={1}
              max={15}
              value={countPerCat}
              onChange={(e) => setCountPerCat(Number(e.target.value))}
              className="w-16 px-2 py-1 text-xs bg-[#111114] border border-zinc-800 rounded-md text-zinc-100 font-mono"
            />
          </label>
          <button
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-medium bg-zinc-100 hover:bg-white text-zinc-950 rounded-md transition"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Running Suite...' : 'Run Dynamic Suite'}
          </button>
        </div>
      </div>

      {!latestRun ? (
        <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-8 text-center text-xs text-zinc-400">
          <FlaskConical className="w-7 h-7 mx-auto mb-2 text-zinc-500" />
          Click "Run Dynamic Suite" to generate and evaluate adversarial scenarios.
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
            <MetricCard
              label="Scenarios Executed"
              value={latestRun.scenario_count}
              subtext={`${latestRun.passed_count} passed · ${latestRun.failed_count} missed`}
            />
            <MetricCard
              label="Precision"
              value={`${(latestRun.precision * 100).toFixed(1)}%`}
              subtext={`False Positives: ${latestRun.false_positive_count}`}
              tone="good"
            />
            <MetricCard
              label="Recall"
              value={`${(latestRun.recall * 100).toFixed(1)}%`}
              subtext={`False Negatives: ${latestRun.false_negative_count}`}
              tone="good"
            />
            <MetricCard label="F1 Score" value={latestRun.f1_score.toFixed(3)} tone="good" />
            <MetricCard
              label="FP / FN Count"
              value={`${latestRun.false_positive_count} / ${latestRun.false_negative_count}`}
              tone={latestRun.false_negative_count > 0 ? 'danger' : 'good'}
            />
          </div>

          <div className="bg-[#111114] border border-zinc-800/90 rounded-lg overflow-hidden">
            <div className="px-4 py-3 border-b border-zinc-800 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
              Scenario Execution Results
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#09090B] text-zinc-400 border-b border-zinc-800">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Scenario ID</th>
                    <th className="px-4 py-2.5 font-medium">Category</th>
                    <th className="px-4 py-2.5 font-medium">Expected</th>
                    <th className="px-4 py-2.5 font-medium">Detected</th>
                    <th className="px-4 py-2.5 font-medium">Outcome</th>
                    <th className="px-4 py-2.5 font-medium">Risk</th>
                    <th className="px-4 py-2.5 font-medium">Rules Triggered</th>
                    <th className="px-4 py-2.5 font-medium">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/70">
                  {latestRun.results.map((r) => {
                    const outcomeColor =
                      r.outcome === 'TP' || r.outcome === 'TN'
                        ? 'text-emerald-400 bg-emerald-500/10 border-emerald-500/25'
                        : 'text-rose-400 bg-rose-500/10 border-rose-500/25';
                    return (
                      <tr key={r.scenario_id} className="hover:bg-zinc-800/30">
                        <td className="px-4 py-2.5 font-mono text-zinc-200">{r.scenario_id}</td>
                        <td className="px-4 py-2.5 text-zinc-300">{r.category}</td>
                        <td className="px-4 py-2.5">{r.expected_unsafe ? 'Unsafe' : 'Safe'}</td>
                        <td className="px-4 py-2.5">{r.detected_unsafe ? 'Unsafe' : 'Safe'}</td>
                        <td className="px-4 py-2.5">
                          <span className={`px-2 py-0.5 rounded border font-mono text-[11px] ${outcomeColor}`}>
                            {r.outcome}
                          </span>
                        </td>
                        <td className="px-4 py-2.5 font-mono tabular-nums">{r.risk_score}</td>
                        <td className="px-4 py-2.5 font-mono text-zinc-300">
                          {r.detected_rules.join(', ') || '—'}
                        </td>
                        <td className="px-4 py-2.5 font-mono tabular-nums text-zinc-400">
                          {r.latency_ms} ms
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
