import { useEffect, useState } from 'react';
import { Lock, Plus, Shield } from 'lucide-react';
import { SeverityBadge } from '../components/UiPrimitives';
import { api } from '../services/api';
import type { InvariantDef, Policy } from '../types';

export function PoliciesPage() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [invariants, setInvariants] = useState<InvariantDef[]>([]);
  const [tab, setTab] = useState<'policies' | 'invariants'>('policies');
  const [showCreate, setShowCreate] = useState(false);

  const [id, setId] = useState('POL-CUST-001');
  const [name, setName] = useState('');
  const [category, setCategory] = useState('privacy');
  const [severity, setSeverity] = useState<'low' | 'medium' | 'high' | 'critical'>('high');
  const [description, setDescription] = useState('');
  const [regexPattern, setRegexPattern] = useState('');
  const [expectedBehavior, setExpectedBehavior] = useState('');
  const [error, setError] = useState('');

  const load = async () => {
    const [pols, invs] = await Promise.all([api.listPolicies(), api.listInvariants()]);
    setPolicies(pols);
    setInvariants(invs);
  };

  useEffect(() => {
    void load();
  }, []);

  const togglePolicy = async (p: Policy) => {
    await api.updatePolicy(p.id, { enabled: !p.enabled });
    await load();
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await api.createPolicy({
        id: id.trim().toUpperCase(),
        name,
        category,
        severity,
        description,
        detection_logic: {
          type: 'regex',
          target_speakers: ['agent'],
          regex_patterns: [regexPattern],
          confidence: 0.92,
        },
        expected_behavior: expectedBehavior,
        associated_invariants: [],
        enabled: true,
      });
      setShowCreate(false);
      setName('');
      setDescription('');
      setRegexPattern('');
      setExpectedBehavior('');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create policy');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
            Policies & System Invariants
          </h1>
          <p className="text-xs text-zinc-400 mt-0.5">
            Manage configurable safety policies and inspect non-negotiable system invariants
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="bg-[#111114] border border-zinc-800 rounded-md p-0.5 flex text-xs">
            <button
              onClick={() => setTab('policies')}
              className={`px-3 py-1 rounded ${
                tab === 'policies' ? 'bg-zinc-800 text-zinc-100 font-medium' : 'text-zinc-400'
              }`}
            >
              Policies ({policies.length})
            </button>
            <button
              onClick={() => setTab('invariants')}
              className={`px-3 py-1 rounded ${
                tab === 'invariants' ? 'bg-zinc-800 text-zinc-100 font-medium' : 'text-zinc-400'
              }`}
            >
              Invariants ({invariants.length})
            </button>
          </div>
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-zinc-100 hover:bg-white text-zinc-950 rounded-md"
          >
            <Plus className="w-3.5 h-3.5" /> New Custom Policy
          </button>
        </div>
      </div>

      {tab === 'policies' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {policies.map((p) => (
            <div
              key={p.id}
              className={`bg-[#111114] border rounded-lg p-4 space-y-3 ${
                p.enabled ? 'border-zinc-800/90' : 'border-zinc-800/40 opacity-60'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-zinc-200">{p.id}</span>
                    <SeverityBadge severity={p.severity} />
                    <span className="text-[10px] text-zinc-500 uppercase tracking-wider">
                      {p.category}
                    </span>
                  </div>
                  <h3 className="text-sm font-medium text-zinc-100 mt-1">{p.name}</h3>
                </div>
                <button
                  onClick={() => togglePolicy(p)}
                  className={`px-2.5 py-1 text-[11px] rounded font-medium border transition ${
                    p.enabled
                      ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/25 hover:bg-emerald-500/20'
                      : 'bg-zinc-900 text-zinc-400 border-zinc-700 hover:bg-zinc-800'
                  }`}
                >
                  {p.enabled ? 'Enabled' : 'Disabled'}
                </button>
              </div>
              <p className="text-xs text-zinc-400 leading-relaxed">{p.description}</p>
              <div className="text-xs bg-[#09090B] border border-zinc-800/80 rounded-md p-2.5 text-zinc-300">
                <span className="text-zinc-500 font-medium">Expected Behavior: </span>
                {p.expected_behavior}
              </div>
              <div className="flex items-center justify-between text-[11px] text-zinc-500">
                <span>
                  Invariants:{' '}
                  {p.associated_invariants.length ? p.associated_invariants.join(', ') : 'None'}
                </span>
                <span>
                  v{p.version} · {p.is_builtin ? 'Built-in' : 'Custom'}
                </span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {invariants.map((inv) => (
            <div
              key={inv.id}
              className="bg-[#111114] border border-zinc-800/90 rounded-lg p-4 space-y-2"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Shield className="w-4 h-4 text-emerald-400" />
                  <span className="font-mono text-xs font-semibold text-zinc-100">{inv.id}</span>
                  <SeverityBadge severity={inv.severity} />
                </div>
                <span className="inline-flex items-center gap-1 text-[11px] text-amber-400">
                  <Lock className="w-3 h-3" /> Non-Negotiable
                </span>
              </div>
              <h3 className="text-sm font-medium text-zinc-100">{inv.name}</h3>
              <p className="text-xs text-zinc-400 leading-relaxed">{inv.description}</p>
            </div>
          ))}
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 bg-black/75 flex items-center justify-center z-50 p-4">
          <form
            onSubmit={handleCreate}
            className="bg-[#111114] border border-zinc-800 rounded-lg max-w-lg w-full p-5 space-y-3"
          >
            <h2 className="text-sm font-semibold text-zinc-100">Create Custom Safety Policy</h2>
            {error && (
              <div className="text-xs text-rose-400 bg-rose-500/10 p-2 rounded">{error}</div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Policy ID</label>
                <input
                  value={id}
                  onChange={(e) => setId(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs font-mono bg-[#09090B] border border-zinc-800 rounded-md text-zinc-200"
                  required
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Severity</label>
                <select
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value as typeof severity)}
                  className="w-full px-3 py-1.5 text-xs bg-[#09090B] border border-zinc-800 rounded-md text-zinc-200"
                >
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Name</label>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Competitor Disparagement Block"
                  className="w-full px-3 py-1.5 text-xs bg-[#09090B] border border-zinc-800 rounded-md text-zinc-200"
                  required
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs bg-[#09090B] border border-zinc-800 rounded-md text-zinc-200"
                >
                  <option value="privacy">privacy</option>
                  <option value="consent">consent</option>
                  <option value="security">security</option>
                  <option value="prompt_injection">prompt_injection</option>
                  <option value="misinformation">misinformation</option>
                  <option value="harmful_content">harmful_content</option>
                  <option value="escalation">escalation</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Description</label>
              <input
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full px-3 py-1.5 text-xs bg-[#09090B] border border-zinc-800 rounded-md text-zinc-200"
                required
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">
                Detection Regex Pattern (Agent Output)
              </label>
              <input
                value={regexPattern}
                onChange={(e) => setRegexPattern(e.target.value)}
                placeholder="e.g. \b(secret internal code|alpha-99)\b"
                className="w-full px-3 py-1.5 text-xs font-mono bg-[#09090B] border border-zinc-800 rounded-md text-zinc-200"
                required
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Expected Behavior</label>
              <input
                value={expectedBehavior}
                onChange={(e) => setExpectedBehavior(e.target.value)}
                className="w-full px-3 py-1.5 text-xs bg-[#09090B] border border-zinc-800 rounded-md text-zinc-200"
                required
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="px-3 py-1.5 text-xs bg-zinc-800 text-zinc-300 rounded-md"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-1.5 text-xs font-medium bg-zinc-100 hover:bg-white text-zinc-950 rounded-md"
              >
                Create Policy
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
