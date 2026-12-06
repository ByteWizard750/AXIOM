import React from 'react';

export function SeverityBadge({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    critical: 'bg-rose-500/10 text-rose-400 border-rose-500/25',
    high: 'bg-amber-500/10 text-amber-400 border-amber-500/25',
    medium: 'bg-yellow-500/10 text-yellow-300 border-yellow-500/25',
    low: 'bg-zinc-500/10 text-zinc-300 border-zinc-700',
    none: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/25',
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-medium border uppercase tracking-wider ${
        styles[severity] || styles.low
      }`}
    >
      {severity}
    </span>
  );
}

export function MetricCard({
  label,
  value,
  subtext,
  tone = 'neutral',
  icon,
}: {
  label: string;
  value: string | number;
  subtext?: string;
  tone?: 'neutral' | 'good' | 'warn' | 'danger';
  icon?: React.ReactNode;
}) {
  const valueTone = {
    neutral: 'text-zinc-100',
    good: 'text-emerald-400',
    warn: 'text-amber-400',
    danger: 'text-rose-400',
  };

  return (
    <div className="bg-[#111114] border border-zinc-800/90 rounded-lg p-4 transition-colors hover:border-zinc-700/80">
      <div className="flex items-center justify-between text-zinc-400 text-[11px] font-medium uppercase tracking-wider">
        <span>{label}</span>
        {icon && <span className="text-zinc-500">{icon}</span>}
      </div>
      <div className={`mt-2 text-2xl font-semibold tracking-tight font-mono tabular-nums ${valueTone[tone]}`}>
        {value}
      </div>
      {subtext && <div className="mt-1 text-xs text-zinc-500">{subtext}</div>}
    </div>
  );
}
