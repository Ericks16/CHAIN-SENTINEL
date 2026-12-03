from typing import Literal

from pydantic import BaseModel

Timeframe = Literal["day", "hour", "minute"]

# Combinations documented by CoinGecko for the pool OHLCV endpoint.
ALLOWED_AGGREGATES: dict[str, tuple[int, ...]] = {
    "day": (1,),
    "hour": (1, 4, 12),
    "minute": (1, 5, 15),
}


class Candle(BaseModel):
    time: int  # unix seconds, candle open
    open: float
    high: float
    low: float
    close: float
    volume: float  # USD


class OhlcvSeries(BaseModel):
    pool_address: str
    pool_name: str | None
    token_role: Literal["base", "quote"] | None
    timeframe: Timeframe
    aggregate: int
    candles: list[Candle]  # ascending by time, unique
