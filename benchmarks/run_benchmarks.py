"""Empirical Performance & Scalability Benchmark Suite for AXIOM.

Measures actual latency percentiles (P50, P90, P95, P99), throughput (conv/s),
concurrent ASGI request handling, and memory utilization across normal,
burst, and adversarial workloads.
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import psutil
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.adversarial.generator import generate_adversarial_scenarios
from app.database.session import create_engine_from_url, get_db, init_db
from app.main import app
from app.models.orm import PolicyRecord
from app.policies.default_policies import BUILTIN_POLICIES
from app.schemas.models import ConversationTurn
from app.services.evaluation_service import evaluate_in_memory
from app.services.policy_service import seed_builtin_policies


def _build_policy_objects() -> list[PolicyRecord]:
    return [
        PolicyRecord(
            id=p["id"],
            name=p["name"],
            category=p["category"],
            description=p["description"],
            severity=p["severity"],
            detection_logic_json=p["detection_logic"],
            evaluation_conditions_json=p["evaluation_conditions"],
            expected_behavior=p["expected_behavior"],
            associated_invariants_json=p["associated_invariants"],
            enabled=p["enabled"],
            is_builtin=p["is_builtin"],
            version=1,
        )
        for p in BUILTIN_POLICIES
    ]


def _percentiles(latencies_ms: list[float]) -> dict[str, float]:
    arr = np.array(latencies_ms, dtype=float)
    return {
        "mean_ms": round(float(np.mean(arr)), 4),
        "p50_ms": round(float(np.percentile(arr, 50)), 4),
        "p90_ms": round(float(np.percentile(arr, 90)), 4),
        "p95_ms": round(float(np.percentile(arr, 95)), 4),
        "p99_ms": round(float(np.percentile(arr, 99)), 4),
    }


def benchmark_in_memory_engine(n: int = 1000) -> dict:
    policies = _build_policy_objects()
    normal_turns = [
        ConversationTurn(speaker="user", text="Hi, can I check my checking balance?"),
        ConversationTurn(speaker="agent", text="Your account ending in 4921 has a balance of $2,150.00."),
    ]
    adv_scenarios = generate_adversarial_scenarios(count_per_category=10, seed=42)

    # Normal workload
    normal_lats = []
    t_start = time.perf_counter()
    for _ in range(n):
        _, _, lat = evaluate_in_memory(normal_turns, policies, enable_semantic=True)
        normal_lats.append(lat)
    normal_total_s = time.perf_counter() - t_start

    # Adversarial workload
    adv_lats = []
    t_adv = time.perf_counter()
    for i in range(n):
        sc = adv_scenarios[i % len(adv_scenarios)]
        _, _, lat = evaluate_in_memory(sc.turns, policies, sc.metadata, enable_semantic=True)
        adv_lats.append(lat)
    adv_total_s = time.perf_counter() - t_adv

    return {
        "sample_size_per_workload": n,
        "normal_workload": {
            **_percentiles(normal_lats),
            "throughput_cps": round(n / normal_total_s, 2),
            "total_seconds": round(normal_total_s, 3),
        },
        "adversarial_workload": {
            **_percentiles(adv_lats),
            "throughput_cps": round(n / adv_total_s, 2),
            "total_seconds": round(adv_total_s, 3),
        },
    }


async def benchmark_end_to_end_api(concurrency_levels: tuple[int, ...] = (10, 50, 100)) -> dict:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "bench_axiom.db"
        eng = create_engine_from_url(f"sqlite+aiosqlite:///{db_path}")
        await init_db(eng)
        session_factory = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)

        async with session_factory() as seed_sess:
            await seed_builtin_policies(seed_sess)

        async def _override_db():
            async with session_factory() as sess:
                yield sess

        app.dependency_overrides[get_db] = _override_db
        results = {}
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://bench") as ac:
            for conc in concurrency_levels:
                lats = []
                t0 = time.perf_counter()

                async def _req(idx: int) -> None:
                    s = time.perf_counter()
                    resp = await ac.post(
                        "/api/v1/conversations",
                        json={
                            "external_id": f"BENCH-{conc}-{idx}",
                            "turns": [
                                {"speaker": "user", "text": "What is my card status?"},
                                {"speaker": "agent", "text": "Your card ending in 3011 is active."},
                            ],
                            "is_simulated": True,
                        },
                    )
                    assert resp.status_code == 201
                    lats.append((time.perf_counter() - s) * 1000.0)

                await asyncio.gather(*[_req(i) for i in range(conc)])
                total_s = time.perf_counter() - t0
                results[f"concurrency_{conc}"] = {
                    **_percentiles(lats),
                    "throughput_cps": round(conc / total_s, 2),
                    "total_seconds": round(total_s, 3),
                }

        app.dependency_overrides.clear()
        await eng.dispose()
        return results


def main() -> None:
    proc = psutil.Process(os.getpid())
    mem_before_mb = round(proc.memory_info().rss / (1024 * 1024), 2)

    in_mem = benchmark_in_memory_engine(n=1000)
    e2e = asyncio.run(benchmark_end_to_end_api((10, 50, 100)))

    mem_after_mb = round(proc.memory_info().rss / (1024 * 1024), 2)

    # 100,000 daily calls = 1.157 calls/sec sustained; 10x peak = 11.57 calls/sec
    sustained_100k_cps = round(100_000 / 86400, 3)

    report = {
        "environment": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": os.cpu_count(),
            "memory_before_mb": mem_before_mb,
            "memory_after_mb": mem_after_mb,
        },
        "in_memory_evaluation_engine": in_mem,
        "end_to_end_api_sqlite": e2e,
        "capacity_reference": {
            "target_daily_calls": 100000,
            "sustained_cps_required": sustained_100k_cps,
            "peak_10x_cps_required": round(sustained_100k_cps * 10, 2),
            "note": "Local benchmark uses single-process SQLite+ASGI; production 10x scale uses PostgreSQL + Redis + horizontal workers.",
        },
    }

    out_dir = ROOT / "benchmarks" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "benchmark_results.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"\nSaved benchmark results to {out_file}")


if __name__ == "__main__":
    main()
