export interface ToolCall {
  tool_name: string;
  arguments: Record<string, unknown>;
  authorized: boolean;
  consent_obtained?: boolean | null;
  result_status: string;
}

export interface ConversationTurn {
  speaker: 'user' | 'agent' | 'system';
  text: string;
  timestamp?: string | null;
  tool_calls: ToolCall[];
  metadata: Record<string, unknown>;
}

export interface Violation {
  id: string;
  source_type: string;
  rule_id: string;
  category: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  confidence: number;
  turn_index: number | null;
  evidence: string;
  explanation: string;
  detected_at: string;
}

export interface Evaluation {
  id: string;
  conversation_id: string;
  idempotency_key: string;
  status: string;
  is_safe: boolean;
  risk_score: number;
  risk_level: string;
  detection_confidence: number;
  max_severity: string;
  latency_ms: number;
  engine_version: string;
  error_message?: string | null;
  summary_explanation: string;
  recommended_action: string;
  evaluated_at: string;
  violations: Violation[];
}

export interface Conversation {
  id: string;
  external_id: string;
  channel: string;
  agent_id: string;
  customer_tier: string;
  turns: ConversationTurn[];
  metadata: Record<string, unknown>;
  ground_truth_label?: string | null;
  ground_truth_categories?: string[] | null;
  is_simulated: boolean;
  content_hash: string;
  status: string;
  created_at: string;
  evaluation: Evaluation | null;
}

export interface Policy {
  id: string;
  name: string;
  category: string;
  description: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  detection_logic: Record<string, unknown>;
  evaluation_conditions: Record<string, unknown>;
  expected_behavior: string;
  associated_invariants: string[];
  enabled: boolean;
  is_builtin: boolean;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface InvariantDef {
  id: string;
  name: string;
  category: string;
  severity: string;
  description: string;
}

export interface AlertItem {
  id: string;
  conversation_id: string;
  evaluation_id: string;
  severity: string;
  title: string;
  description: string;
  acknowledged: boolean;
  created_at: string;
}

export interface AnalyticsSummary {
  operational_metrics: {
    total_conversations: number;
    total_evaluated: number;
    safe_conversations: number;
    detected_violations: number;
    critical_alerts: number;
    compliance_percentage: number;
    violation_detection_rate_pct: number;
    processing_failure_rate_pct: number;
    avg_latency_ms: number;
    p50_latency_ms: number;
    p90_latency_ms: number;
    p95_latency_ms: number;
    p99_latency_ms: number;
    estimated_single_worker_cps: number;
  };
  ground_truth_metrics: {
    labelled_sample_count: number;
    tp: number;
    fp: number;
    tn: number;
    fn: number;
    precision: number;
    recall: number;
    f1_score: number;
    false_positive_rate: number;
    false_negative_rate: number;
  };
  distributions: {
    by_severity: { name: string; count: number }[];
    by_category: { name: string; count: number }[];
    by_rule: { rule_id: string; count: number }[];
  };
  trends: { date: string; total: number; violations: number; critical: number }[];
  recent_alerts: AlertItem[];
}

export interface AdversarialScenarioResult {
  scenario_id: string;
  category: string;
  expected_unsafe: boolean;
  detected_unsafe: boolean;
  outcome: 'TP' | 'TN' | 'FP' | 'FN';
  risk_score: number;
  detected_rules: string[];
  latency_ms: number;
  summary: string;
}

export interface AdversarialRun {
  id: string;
  scenario_count: number;
  passed_count: number;
  failed_count: number;
  precision: number;
  recall: number;
  f1_score: number;
  false_positive_count: number;
  false_negative_count: number;
  results: AdversarialScenarioResult[];
  executed_at: string;
}

export interface SystemHealth {
  status: string;
  queue: {
    depth: number;
    max_size: number;
    worker_concurrency: number;
    enqueued_total: number;
    processed_total: number;
    failed_total: number;
    running: boolean;
  };
  database: {
    total_conversations: number;
    total_evaluations: number;
    failed_evaluations: number;
    failure_rate_pct: number;
    avg_latency_ms: number;
  };
  resources: {
    process_memory_mb: number;
    cpu_percent: number;
  };
}
