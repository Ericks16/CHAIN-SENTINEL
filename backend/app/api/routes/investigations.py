from fastapi import APIRouter, Depends

from app.api.deps import get_account, get_coingecko, get_investigations, optional_wallet, require_trusted_origin
from app.core.rate_limit import investigate_rate_limit
from app.core.solana import validate_solana_address
from app.schemas.investigation import InvestigationReport
from app.services.account import AccountService
from app.services.coingecko import CoinGeckoService
from app.services.investigation import InvestigationService

router = APIRouter(prefix="/investigations", tags=["investigations"])


@router.post(
    "/solana/{address}",
    response_model=InvestigationReport,
    dependencies=[Depends(investigate_rate_limit), Depends(require_trusted_origin)],
)
async def investigate_solana_token(
    address: str,
    wallet: str | None = Depends(optional_wallet),
    service: InvestigationService = Depends(get_investigations),
    account: AccountService = Depends(get_account),
    coingecko: CoinGeckoService = Depends(get_coingecko),
) -> InvestigationReport:
    """Runs the multi-agent investigation. POST because it can trigger paid LLM calls.

    Signed-in users also get the run saved to their reports (`saved_report_id`)."""
    validated = validate_solana_address(address)
    report = await service.investigate(validated)
    if wallet is None or report.agent_status in ("failed",):
        return report
    analysis = await coingecko.get_solana_token_analysis(validated)
    report_id = await account.save_report(wallet, analysis, report)
    return report.model_copy(update={"saved_report_id": report_id})
