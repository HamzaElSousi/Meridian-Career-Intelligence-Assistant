from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Metrics:
    requests: int = 0
    chat_requests: int = 0
    retrieval_ms_total: float = 0.0
    retrieval_calls: int = 0
    llm_ms_total: float = 0.0
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    grounding_passes: int = 0
    grounding_failures: int = 0
    provider_errors: int = 0
    last_request_id: str = ""
    last_provider: str = ""
    last_intent: str = ""
    last_grounding_passed: bool | None = None
    last_retrieval: list[dict[str, object]] = field(default_factory=list)

    def snapshot(self) -> dict[str, object]:
        return {
            "requests": self.requests,
            "chat_requests": self.chat_requests,
            "retrieval_calls": self.retrieval_calls,
            "retrieval_latency_ms_avg": _avg(self.retrieval_ms_total, self.retrieval_calls),
            "llm_calls": self.llm_calls,
            "llm_latency_ms_avg": _avg(self.llm_ms_total, self.llm_calls),
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "grounding_passes": self.grounding_passes,
            "grounding_failures": self.grounding_failures,
            "provider_errors": self.provider_errors,
            "last_request_id": self.last_request_id,
            "last_provider": self.last_provider,
            "last_intent": self.last_intent,
            "last_grounding_passed": self.last_grounding_passed,
            "last_retrieval": self.last_retrieval,
        }


def _avg(total: float, count: int) -> float:
    if count == 0:
        return 0.0
    return round(total / count, 2)
