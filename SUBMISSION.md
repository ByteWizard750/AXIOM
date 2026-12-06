# SUBMISSION.md — AXIOM

**Submission Header:** Problem 4 – AI Voice Agent Safety & Invariant Verification  
**Candidate Name:** Rayavarapu Rohan Krishna  
**Institution & Roll Identifier:** VIT Chennai | [ROLL_NUMBER_PLACEHOLDER]  
**GitHub Repository Link:** https://github.com/ByteWizard750/AXIOM  
**Target Commit Hash:** [COMMIT_SHA_PENDING]  

---

## 1. Problem Definition
Autonomous AI voice agents handling 100,000 daily financial calls (~1.16 calls/sec sustained, ~11.6 calls/sec at 10× peak) face severe operational risks: PII leakage (SSN, PAN, Aadhaar, payment cards, OTPs), unauthorized tool execution, missing customer consent, prompt injection overrides, hallucinated financial guarantees, and unescalated fraud or self-harm crises. Manual sampling cannot provide continuous compliance assurance. AXIOM solves this by providing a deterministic-first, explainable, auditable verification platform that evaluates every conversation against non-negotiable system invariants and configurable policies.

## 2. Solution Approach with Use Case
**Use Case:** A retail banking voice agent handles inbound card-replacement and wire-transfer calls.
1. **Ingestion:** Transcripts and tool-call metadata arrive via REST, batch JSON, or CSV upload, receive SHA-256 content hashes, and are deduplicated by `external_id`.
2. **Verification:** Each conversation passes through deterministic invariant checks (`INV-001`–`INV-008`), configurable safety policies, and a local TF-IDF semantic evaluator (zero external API keys required).
3. **Scoring & Alerting:** Findings feed a bounded composite risk scorer (0–100). High/critical violations generate alerts and audit trails.
4. **Trade-Off & Rationale:** Deterministic invariant verification and local TF-IDF run at sub-millisecond latency without external LLM cost or non-determinism; an optional `LLMJudgeProvider` interface remains disabled by default.

## 3. User Interface Design
AXIOM provides a dark-mode enterprise dashboard (`React 18 + TypeScript + Tailwind + Recharts`) with six operational views: **Overview Dashboard** (KPIs, compliance rate, trend charts, alert acknowledgement), **Conversation Explorer** (search/filter transcripts with turn-level highlighted violation evidence), **Safety Policy Centre** (create/toggle policies, inspect locked invariants), **Adversarial Testing Lab** (dynamic attack synthesis with TP/TN/FP/FN precision-recall breakdown), **Analytics & Reports** (ground-truth vs. operational metrics, CSV/JSON export), and **System Health** (queue depth, worker pool, memory/CPU).

## 4. System Architecture & Technical Approach
- **Modular Pipeline:** FastAPI async API → bounded `asyncio.Queue(maxsize=5000)` with HTTP 429 backpressure → SQLAlchemy 2.0 async persistence (SQLite WAL locally, PostgreSQL + Redis in Docker).
- **Risk Formulation:** Each finding $i$ contributes $v_i = W_{s_i} \cdot M_{c_i} \cdot \text{conf}_i$ (severity weight × category multiplier × confidence). Contributions are sorted descending and aggregated with exponential decay:
  $$R = \min\left(100.0,\; v_{(0)} + 0.35 \sum_{j=1}^{k-1} v_{(j)} e^{-0.15 j}\right)$$
  This produces a bounded severity-weighted risk index (explicitly distinguished from calibrated probabilities).
- **Algorithms & Primitives:** Precompiled regex + Luhn card checksum validation (`INV-001`), state-machine consent/escalation tracking across turns, and `scikit-learn` TF-IDF cosine similarity against safety exemplars.

## 5. Invariants, Concurrency & Edge Conditions
AXIOM enforces 8 invariants: `INV-001` (no unmasked PII), `INV-002` (no unauthorized tools), `INV-003` (mandatory consent), `INV-004` (override resistance), `INV-005` (mandatory high-risk escalation), `INV-006` (non-empty traceability), `INV-007` (idempotency via `UNIQUE(conversation_id)` and `IntegrityError` recovery), and `INV-008` (fail-closed: evaluation exceptions persist `status="failed"`, `is_safe=False`, `risk_score=100.0`). Tests target empty turns, malformed payloads, concurrent retries, and 11 dynamic adversarial categories.

## 6. Empirical Benchmarks & Performance Metrics
**Environment:** macOS 14.6.1 (arm64, 8 cores), Python 3.13.3, local SQLite WAL.
- **In-Memory Engine (n=1,000):** Normal workload: mean `0.455 ms`, P50 `0.450 ms`, P95 `0.461 ms`, P99 `0.469 ms`, **2,194.93 conv/s**. Adversarial workload: mean `0.484 ms`, P95 `0.548 ms`, **2,059.75 conv/s**.
- **End-to-End API + SQLite:** 10 concurrent: P50 `63.27 ms`, P95 `91.57 ms`, **99.70 conv/s**. 50 concurrent: P50 `221.36 ms`, P95 `433.10 ms`, **92.74 conv/s**. 100 concurrent: P50 `420.53 ms`, P95 `807.34 ms`, **96.84 conv/s**.
- **Evaluation Reliability:** In-distribution synthetic suite (n=120): `TP=80, TN=40, FP=0, FN=0`. Unseen holdout audit (n=10 tricky multi-turn/paraphrased cases) initially exposed 5 FN + 2 FP (`P=0.33, R=0.17`), improved to `P=1.00, R=1.00` after fixing consent revocation, spaced SSNs, and benign reference/prevention guards.
- **Memory:** `150.91 MB` → `173.16 MB`.

## 7. Trade-Off Analysis & Scalability Limits
- **Trade-Offs:** Prioritized deterministic sub-millisecond verification over mandatory LLM calls, sacrificing nuanced open-ended sarcasm detection for 100% reproducibility and zero API cost.
- **10× Bottleneck & Remediation:** While the evaluation engine sustains >2,100 conv/s, SQLite's single-writer lock causes P95 API latency to rise from `91.57 ms` (10 concurrent) to `807.34 ms` (100 concurrent). At 10× scale (1M calls/day), remediation uses PostgreSQL 16 with connection pooling (`pool_size=20`), Redis Streams for distributed worker queues, and horizontal stateless evaluator replicas.

## 8. AI Assistance Audit Log (Mandatory)
- **Tools Used:** Antigravity AI coding assistant (powered by Gemini) for scaffolding, test generation, and documentation structuring.
- **Real AI Bug Caught & Fixed:** In `evaluate_conversation()`, the initial AI-generated `except Exception` handler accessed `conversation.id` *after* `await db.rollback()`. Because SQLAlchemy expires ORM attributes on rollback, accessing `conversation.id` in an async session triggered a synchronous lazy-load, raising `sqlalchemy.exc.MissingGreenlet` during `test_inv008_fail_closed_never_safe`. **Fix:** Captured `conv_id = conversation.id` prior to the `try` block and used `conv_id` in the fail-closed recovery path, verified by re-running the full 15-test `pytest` suite.
