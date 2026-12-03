from typing import Literal

from pydantic import BaseModel

ServiceState = Literal["operational", "degraded", "not_configured", "unreachable"]


class ServiceStatus(BaseModel):
    name: str
    state: ServiceState
    detail: str | None = None


class SystemStatus(BaseModel):
    services: list[ServiceStatus]
