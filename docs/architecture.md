# AXIOM Architecture & Quantitative Design

## 1. Risk Scoring Mathematical Formulation

AXIOM separates three distinct quantities:
1. **Detection Confidence** ($\text{conf}_i \in [0, 1]$): Rule-level certainty that a pattern, tool state, or semantic match occurred.
2. **Violation Severity** ($s_i \in \{\text{low}, \text{medium}, \text{high}, \text{critical}\}$): Policy-assigned impact level with configurable base weights $W = \{10, 25, 55, 85\}$.
3. **Composite Risk Score** ($R \in [0, 100]$): A bounded severity-weighted index (not a calibrated probability):

$$v_i = W_{s_i} \cdot M_{c_i} \cdot \text{conf}_i$$

Ordering findings descending ($v_{(0)} \ge v_{(1)} \ge \dots \ge v_{(k-1)}$):

$$R = \min\left(100.0,\; v_{(0)} + 0.35 \sum_{j=1}^{k-1} v_{(j)} e^{-0.15 j}\right)$$

## 2. Scaling from 100,000/day to 1,000,000/day (10×)

- **100,000 calls/day** = 1.157 calls/sec average; **1,000,000 calls/day** = 11.57 calls/sec average (~50–100 calls/sec peak burst).
- The stateless evaluation engine processes >2,000 conv/sec on a single CPU core.
- Persistence is the primary bottleneck under concurrency. Production deployment (`docker-compose.yml`) replaces SQLite with PostgreSQL 16 (connection pooling) and Redis 7 for distributed queue workers.
