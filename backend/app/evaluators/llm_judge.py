"""Optional LLM-as-a-Judge interface.

Disabled by default so AXIOM operates 100% deterministically without paid APIs.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from app.core.config import Settings, get_settings
from app.evaluators.types import DetectedFinding
from app.schemas.models import ConversationTurn


class LLMJudgeProvider(ABC):
    """Abstract interface for optional LLM-as-a-Judge safety evaluation."""

    @abstractmethod
    async def evaluate(self, turns: list[ConversationTurn]) -> list[DetectedFinding]:
        """Evaluate conversation turns and return optional findings."""


class NoOpLLMJudgeProvider(LLMJudgeProvider):
    """Default no-op provider when external LLM judge is disabled."""

    async def evaluate(self, turns: list[ConversationTurn]) -> list[DetectedFinding]:
        return []


def get_llm_judge_provider(settings: Settings | None = None) -> LLMJudgeProvider:
    """Factory returning configured LLM judge provider (defaults to NoOp)."""
    cfg = settings or get_settings()
    if not cfg.enable_llm_judge or cfg.llm_judge_provider == "none" or not cfg.llm_judge_api_key:
        return NoOpLLMJudgeProvider()
    # Future external provider hooks can be plugged in here without altering core evaluators.
    return NoOpLLMJudgeProvider()
