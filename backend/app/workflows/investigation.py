"""LangGraph workflow:

    START ─┬─ security_analyst ─┐
           └─ market_analyst  ──┴─ auditor ─ synthesizer ─ END

The collector step is the CoinGecko service (run before the graph, cached). Analysts run in parallel;
the auditor joins them and filters their output; the synthesizer writes the summary.
"""

import asyncio
import logging
import operator
from datetime import UTC, datetime
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.analysts import MARKET_ANALYST, SECURITY_ANALYST, AnalystScope, run_analyst
from app.agents.auditor import audit_findings
from app.agents.synthesizer import summarize
from app.schemas.investigation import AgentStatus, Finding, InvestigationReport, RawFinding
from app.schemas.token import TokenAnalysis
from app.services.llm import LLMClient

logger = logging.getLogger("chainsentinel.workflow")


class InvestigationState(TypedDict):
    analysis: TokenAnalysis
    raw_findings: Annotated[list[tuple[str, RawFinding]], operator.add]
    failed_agents: Annotated[list[str], operator.add]
    verified: list[Finding]
    rejected: list[Finding]
    summary: str
    summary_source: str


def build_investigation_graph(llm: LLMClient, timeout_seconds: float):
    def analyst_node(scope: AnalystScope):
        async def node(state: InvestigationState) -> dict:
            try:
                findings = await asyncio.wait_for(run_analyst(llm, scope, state["analysis"]), timeout_seconds)
                return {"raw_findings": findings}
            except Exception as exc:  # noqa: BLE001
                # Log only the exception type: provider messages can echo request details.
                logger.warning("Agent %s failed (%s)", scope.name, type(exc).__name__)
                return {"failed_agents": [scope.name]}

        return node

    async def auditor_node(state: InvestigationState) -> dict:
        verified, rejected = audit_findings(state["analysis"], state["raw_findings"])
        return {"verified": verified, "rejected": rejected}

    async def synthesizer_node(state: InvestigationState) -> dict:
        summary, source = await summarize(llm, state["analysis"], state["verified"])
        return {"summary": summary, "summary_source": source}

    graph = StateGraph(InvestigationState)
    graph.add_node("security_analyst", analyst_node(SECURITY_ANALYST))
    graph.add_node("market_analyst", analyst_node(MARKET_ANALYST))
    graph.add_node("auditor", auditor_node)
    graph.add_node("synthesizer", synthesizer_node)
    graph.add_edge(START, "security_analyst")
    graph.add_edge(START, "market_analyst")
    graph.add_edge(["security_analyst", "market_analyst"], "auditor")
    graph.add_edge("auditor", "synthesizer")
    graph.add_edge("synthesizer", END)
    return graph.compile()


async def run_investigation(llm: LLMClient, analysis: TokenAnalysis, timeout_seconds: float) -> InvestigationReport:
    graph = build_investigation_graph(llm, timeout_seconds)
    state = await graph.ainvoke(
        {
            "analysis": analysis,
            "raw_findings": [],
            "failed_agents": [],
            "verified": [],
            "rejected": [],
            "summary": "",
            "summary_source": "deterministic",
        }
    )

    failed = state["failed_agents"]
    status: AgentStatus
    message: str | None = None
    if len(failed) == 2:
        status, message = "failed", "Both analyst agents failed (model error or timeout). Showing deterministic results only."
    elif failed:
        status, message = "partial", f"Agent(s) failed and were skipped: {', '.join(sorted(failed))}."
    else:
        status = "completed"
        if not state["verified"]:
            message = "The agents produced no finding that passed the audit."

    return InvestigationReport(
        address=analysis.profile.address,
        agent_status=status,
        status_message=message,
        summary=state["summary"],
        summary_source=state["summary_source"],  # type: ignore[arg-type]
        findings=state["verified"],
        rejected_findings=state["rejected"],
        risk_index=analysis.risk_index,
        model=llm.model_name,
        generated_at=datetime.now(UTC),
    )
