from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any


class AgentDeadlineExceeded(TimeoutError):
    """Raised when the request-wide execution budget has been exhausted."""


class LLMCallBudgetExceeded(RuntimeError):
    """Raised before an LLM call would exceed the configured request budget."""


@dataclass(frozen=True)
class RuntimeBudget:
    total_timeout_seconds: float
    max_llm_calls: int

    def ensure_llm_call_available(self, state: dict[str, Any]) -> None:
        current_calls = max(0, int(state.get("llm_call_count", 0) or 0))
        max_calls = max(0, int(self.max_llm_calls))
        if current_calls >= max_calls:
            raise LLMCallBudgetExceeded(
                f"LLM call budget exhausted: current={current_calls}, max={max_calls}"
            )

    def llm_count_update(
        self,
        state: dict[str, Any],
        *,
        count: int = 1,
    ) -> dict[str, int]:
        current_calls = max(0, int(state.get("llm_call_count", 0) or 0))
        next_count = current_calls + max(0, count)
        return {"llm_call_count": min(max(0, int(self.max_llm_calls)), next_count)}

    def effective_timeout_seconds(
        self,
        state: dict[str, Any],
        configured_timeout_seconds: float,
    ) -> float:
        configured_timeout = max(0.001, float(configured_timeout_seconds))
        started_at = state.get("_started_monotonic")
        if self.total_timeout_seconds <= 0 or not isinstance(started_at, (int, float)):
            return configured_timeout

        remaining = self.total_timeout_seconds - (time.perf_counter() - started_at)
        if remaining <= 0.001:
            raise AgentDeadlineExceeded(
                "Agent request deadline exceeded: "
                f"max={self.total_timeout_seconds:.3f}s"
            )
        return max(0.001, min(configured_timeout, remaining))

    def snapshot(
        self,
        state: dict[str, Any],
        *,
        web_search_timeout_seconds: float,
        validation_timeout_seconds: float,
    ) -> dict[str, Any]:
        started_at = state.get("_started_monotonic")
        elapsed_ms = (
            int((time.perf_counter() - started_at) * 1000)
            if isinstance(started_at, (int, float))
            else None
        )
        total_timeout_ms = (
            int(self.total_timeout_seconds * 1000)
            if self.total_timeout_seconds > 0
            else None
        )
        remaining_ms = (
            max(0, total_timeout_ms - elapsed_ms)
            if total_timeout_ms is not None and elapsed_ms is not None
            else None
        )
        return {
            "agent_total_timeout_seconds": self.total_timeout_seconds,
            "web_search_timeout_seconds": web_search_timeout_seconds,
            "validation_timeout_seconds": validation_timeout_seconds,
            "agent_elapsed_ms": elapsed_ms,
            "agent_remaining_ms": remaining_ms,
        }
