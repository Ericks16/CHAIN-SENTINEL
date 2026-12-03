"""TEST MOCK: a scripted stand-in for the LLM. It never represents real model output."""

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.schemas.investigation import AnalystOutput, RawFinding, SummaryOutput


class FakeLLM:
    model_name = "fake-llm (TEST MOCK)"

    def __init__(self, handler: Callable[[type[BaseModel], str], Any]) -> None:
        self._handler = handler
        self.calls: list[tuple[str, str]] = []  # (schema name, prompt)

    async def generate(self, schema: type[BaseModel], system: str, prompt: str) -> Any:
        self.calls.append((schema.__name__, prompt))
        result = self._handler(schema, prompt)
        if isinstance(result, Exception):
            raise result
        return result


def finding(claim: str, *evidence_ids: str, confidence: str = "medium") -> RawFinding:
    return RawFinding(claim=claim, evidence_ids=list(evidence_ids), confidence=confidence)  # type: ignore[arg-type]


def scripted(security: list[RawFinding] | Exception, market: list[RawFinding] | Exception, summary: str | Exception) -> FakeLLM:
    """Routes by schema and by the analyst focus text present in the prompt."""

    def handler(schema: type[BaseModel], prompt: str) -> Any:
        if schema is SummaryOutput:
            return summary if isinstance(summary, Exception) else SummaryOutput(summary=summary)
        scripted_result = security if "token security" in prompt else market
        if isinstance(scripted_result, Exception):
            return scripted_result
        return AnalystOutput(findings=scripted_result)

    return FakeLLM(handler)
