from fastapi import HTTPException, Request

from app.core.errors import UnauthorizedError
from app.services.account import AccountService
from app.services.auth import AuthService
from app.services.coingecko import CoinGeckoService
from app.services.investigation import InvestigationService
from app.services.store import Store

SESSION_COOKIE = "cs_session"


def get_coingecko(request: Request) -> CoinGeckoService:
    return request.app.state.coingecko


def get_investigations(request: Request) -> InvestigationService:
    return request.app.state.investigations


def get_auth(request: Request) -> AuthService:
    return request.app.state.auth


def get_account(request: Request) -> AccountService:
    return request.app.state.account


def get_store(request: Request) -> Store:
    return request.app.state.store


def optional_wallet(request: Request) -> str | None:
    """The signed-in wallet from the session cookie, or None."""
    auth: AuthService = request.app.state.auth
    return auth.read_token(request.cookies.get(SESSION_COOKIE))


def current_wallet(request: Request) -> str:
    wallet = optional_wallet(request)
    if wallet is None:
        raise UnauthorizedError("Sign in with your wallet to use this feature.")
    return wallet


def require_trusted_origin(request: Request) -> None:
    """CSRF defense in depth for state-changing requests (on top of SameSite=Lax cookies):
    if the browser sent an Origin header it must be one of ours."""
    origin = request.headers.get("origin")
    if origin is not None and origin not in request.app.state.settings.cors_origin_list:
        raise HTTPException(status_code=403, detail="Untrusted origin.")
