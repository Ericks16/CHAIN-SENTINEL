from fastapi import APIRouter, Depends

from app.api.deps import get_coingecko
from app.schemas.system import ServiceStatus, SystemStatus
from app.services.coingecko import CoinGeckoService

router = APIRouter(tags=["system"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "chainsentinel-api"}


@router.get("/system/status", response_model=SystemStatus)
async def system_status(coingecko: CoinGeckoService = Depends(get_coingecko)) -> SystemStatus:
    return SystemStatus(
        services=[
            ServiceStatus(name="ChainSentinel API", state="operational"),
            await coingecko.get_status(),
        ]
    )
