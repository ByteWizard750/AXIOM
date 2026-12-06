import { useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  FlaskConical,
  LayoutDashboard,
  MessageSquareText,
  Shield,
} from 'lucide-react';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { AdversarialPage } from './pages/AdversarialPage';
import { ConversationsPage } from './pages/ConversationsPage';
import { OverviewPage } from './pages/OverviewPage';
import { PoliciesPage } from './pages/PoliciesPage';
import { SystemHealthPage } from './pages/SystemHealthPage';
import { api } from './services/api';
import type { AnalyticsSummary } from './types';

type PageId = 'overview' | 'conversations' | 'policies' | 'adversarial' | 'analytics' | 'health';

const NAV_ITEMS: { id: PageId; label: string; icon: typeof LayoutDashboard }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'conversations', label: 'Conversations', icon: MessageSquareText },
  { id: 'policies', label: 'Policies & Invariants', icon: Shield },
  { id: 'adversarial', label: 'Adversarial Lab', icon: FlaskConical },
  { id: 'analytics', label: 'Analytics & Reports', icon: BarChart3 },
  { id: 'health', label: 'System Health', icon: Activity },
];

export function App() {
  const [activePage, setActivePage] = useState<PageId>('overview');
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  const refreshSummary = async () => {
    try {
      setApiError(null);
      const data = await api.getAnalyticsSummary();
      setSummary(data);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : 'Unable to reach AXIOM API');
    }
  };

  useEffect(() => {
    void refreshSummary();
  }, []);

  return (
    <div className="min-h-screen flex bg-[#09090B] text-zinc-100">
      {/* Compact Enterprise Left Rail */}
      <aside className="w-60 shrink-0 border-r border-zinc-800/80 bg-[#0C0C0F] flex flex-col">
        <div className="px-5 py-4 border-b border-zinc-800/80">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-md bg-zinc-100 text-zinc-950 flex items-center justify-center font-mono font-bold text-sm tracking-tighter">
              AX
            </div>
            <div>
              <div className="text-sm font-semibold tracking-wider text-zinc-100">AXIOM</div>
              <div className="text-[10px] text-zinc-500 tracking-wide">
                Voice Safety Console
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 px-2.5 py-3 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActivePage(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors ${
                  active
                    ? 'bg-zinc-800/90 text-zinc-100'
                    : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/40'
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-emerald-400' : 'text-zinc-500'}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-zinc-800/80 text-[11px] text-zinc-500 space-y-1.5">
          <div className="flex items-center justify-between">
            <span>Status</span>
            <span className="inline-flex items-center gap-1.5 text-emerald-400 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              Operational
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>Engine</span>
            <span className="font-mono text-zinc-300">v1.0.0 · Local</span>
          </div>
        </div>
      </aside>

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-12 border-b border-zinc-800/80 bg-[#0C0C0F]/70 px-6 lg:px-8 flex items-center justify-between text-xs">
          <div className="flex items-center gap-2 text-zinc-400">
            <span className="text-zinc-500">Problem 4</span>
            <span className="text-zinc-700">/</span>
            <span className="text-zinc-200 font-medium">
              {NAV_ITEMS.find((n) => n.id === activePage)?.label}
            </span>
          </div>
          <div className="flex items-center gap-3 text-[11px] text-zinc-500 font-mono">
            <span>8 Invariants Active</span>
            <span className="text-zinc-700">·</span>
            <span>Deterministic Core</span>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          {apiError && (
            <div className="mb-4 p-3 rounded-md bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
              Backend connection notice: {apiError}
            </div>
          )}
          {activePage === 'overview' && (
            <OverviewPage summary={summary} onRefresh={() => void refreshSummary()} />
          )}
          {activePage === 'conversations' && (
            <ConversationsPage onUpdated={() => void refreshSummary()} />
          )}
          {activePage === 'policies' && <PoliciesPage />}
          {activePage === 'adversarial' && <AdversarialPage />}
          {activePage === 'analytics' && <AnalyticsPage summary={summary} />}
          {activePage === 'health' && <SystemHealthPage />}
        </main>
      </div>
    </div>
  );
}

export default App;
