from fastapi import APIRouter, Depends, Query

from app.api.deps import get_coingecko
from app.core.rate_limit import analyze_rate_limit
from app.core.solana import validate_solana_address
from app.schemas.ohlcv import OhlcvSeries, Timeframe
from app.schemas.token import TokenAnalysis
from app.services.coingecko import MAX_OHLCV_LIMIT, CoinGeckoService

router = APIRouter(prefix="/tokens", tags=["tokens"])


@router.get(
    "/solana/{address}/ohlcv",
    response_model=OhlcvSeries,
    dependencies=[Depends(analyze_rate_limit)],
)
async def get_solana_token_ohlcv(
    address: str,
    timeframe: Timeframe = "hour",
    aggregate: int = Query(default=1, ge=1),
    limit: int = Query(default=168, ge=1, le=MAX_OHLCV_LIMIT),
    coingecko: CoinGeckoService = Depends(get_coingecko),
) -> OhlcvSeries:
    return await coingecko.get_solana_token_ohlcv(validate_solana_address(address), timeframe, aggregate, limit)


@router.get(
    "/solana/{address}",
    response_model=TokenAnalysis,
    dependencies=[Depends(analyze_rate_limit)],
)
async def get_solana_token(
    address: str,
    coingecko: CoinGeckoService = Depends(get_coingecko),
) -> TokenAnalysis:
    return await coingecko.get_solana_token_analysis(validate_solana_address(address))
