from datetime import UTC, datetime

from app.agents.synthesizer import deterministic_summary
from app.core.cache import TTLCache
from app.core.config import Settings
from app.schemas.investigation import InvestigationReport
from app.services.coingecko import CoinGeckoService
from app.services.llm import LLMClient
from app.workflows.investigation import run_investigation


class InvestigationService:
    def __init__(self, settings: Settings, coingecko: CoinGeckoService, llm: LLMClient | None) -> None:
        self._settings = settings
        self._coingecko = coingecko
        self._llm = llm
        # LLM calls cost money: cache whole reports for a while.
        self._cache: TTLCache[InvestigationReport] = TTLCache(settings.investigation_cache_ttl_seconds)

    @property
    def llm_configured(self) -> bool:
        return self._llm is not None

    async def investigate(self, address: str) -> InvestigationReport:
        """`address` must already be validated."""
        cached = self._cache.get(address)
        if cached is not None:
            return cached

        analysis = await self._coingecko.get_solana_token_analysis(address)

        if self._llm is None:
            # Honest degradation: deterministic signals and index only, clearly labeled.
            return InvestigationReport(
                address=address,
                agent_status="not_configured",
                status_message="GEMINI_API_KEY is not set on the backend, so the AI agents did not run. "
                "Showing the deterministic risk index and signals only.",
                summary=deterministic_summary(analysis),
                summary_source="deterministic",
                findings=[],
                rejected_findings=[],
                risk_index=analysis.risk_index,
                model=None,
                generated_at=datetime.now(UTC),
            )

        report = await run_investigation(self._llm, analysis, self._settings.llm_timeout_seconds)
        if report.agent_status in ("completed", "partial"):
            self._cache.set(address, report)
        return report
