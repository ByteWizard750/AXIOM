import type {
  AdversarialRun,
  AlertItem,
  AnalyticsSummary,
  Conversation,
  InvariantDef,
  Policy,
  SystemHealth,
} from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getAnalyticsSummary: () => request<AnalyticsSummary>('/api/v1/analytics/summary'),
  getSystemHealth: () => request<SystemHealth>('/api/v1/system/health'),
  listConversations: (params: {
    q?: string;
    severity?: string;
    category?: string;
    is_safe?: string;
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set('q', params.q);
    if (params.severity) qs.set('severity', params.severity);
    if (params.category) qs.set('category', params.category);
    if (params.is_safe === 'true' || params.is_safe === 'false') qs.set('is_safe', params.is_safe);
    qs.set('limit', String(params.limit ?? 100));
    return request<Conversation[]>(`/api/v1/conversations?${qs.toString()}`);
  },
  ingestConversation: (payload: unknown) =>
    request<Conversation>('/api/v1/conversations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listPolicies: () => request<Policy[]>('/api/v1/policies'),
  createPolicy: (payload: unknown) =>
    request<Policy>('/api/v1/policies', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updatePolicy: (id: string, payload: unknown) =>
    request<Policy>(`/api/v1/policies/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  listInvariants: () => request<InvariantDef[]>('/api/v1/invariants'),
  getAdversarialCategories: () => request<string[]>('/api/v1/adversarial/categories'),
  runAdversarial: (payload: { count_per_category: number; categories?: string[]; seed?: number }) =>
    request<AdversarialRun>('/api/v1/adversarial/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listAdversarialRuns: () => request<AdversarialRun[]>('/api/v1/adversarial/runs'),
  acknowledgeAlert: (id: string) =>
    request<AlertItem>(`/api/v1/alerts/${id}/acknowledge`, { method: 'POST' }),
  exportReportUrl: (format: 'json' | 'csv') => `${API_BASE}/api/v1/reports/export?format=${format}`,
};
