import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import account as account_routes
from app.api.routes import auth as auth_routes
from app.api.routes import health, tokens
from app.api.routes import investigations as investigations_routes
from app.core.config import Settings, get_settings, production_warnings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import request_context
from app.services.account import AccountService
from app.services.auth import AuthService
from app.services.coingecko import CoinGeckoService
from app.services.investigation import InvestigationService
from app.services.llm import LLMClient, build_llm_client
from app.services.store import Store, build_store


def create_app(
    settings: Settings | None = None,
    coingecko: CoinGeckoService | None = None,
    llm: LLMClient | None = None,
    store: Store | None = None,
    auth: AuthService | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    service = coingecko or CoinGeckoService(settings)
    investigations = InvestigationService(settings, service, llm if llm is not None else build_llm_client(settings))
    store = store if store is not None else build_store(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await service.aclose()
        close = getattr(store, "aclose", None)
        if close is not None:
            await close()

    app = FastAPI(title="ChainSentinel API", version="0.1.0", lifespan=lifespan)
    app.state.coingecko = service
    app.state.investigations = investigations
    app.state.store = store
    app.state.auth = auth or AuthService(settings)
    app.state.account = AccountService(settings, store, service)
    app.state.settings = settings

    for warning in production_warnings(settings):
        logging.getLogger("chainsentinel.config").warning(warning)

    app.middleware("http")(request_context)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,  # explicit origins only: required when credentials are allowed
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    for router in (health.router, tokens.router, investigations_routes.router, auth_routes.router, account_routes.router):
        app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
