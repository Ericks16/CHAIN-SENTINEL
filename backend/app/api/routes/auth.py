from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import SESSION_COOKIE, current_wallet, get_auth, require_trusted_origin
from app.core.rate_limit import auth_rate_limit
from app.schemas.account import Challenge, ChallengeRequest, Me, VerifyRequest
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/challenge", response_model=Challenge, dependencies=[Depends(auth_rate_limit)])
async def create_challenge(body: ChallengeRequest, auth: AuthService = Depends(get_auth)) -> Challenge:
    return auth.create_challenge(body.address)


@router.post("/verify", response_model=Me, dependencies=[Depends(auth_rate_limit), Depends(require_trusted_origin)])
async def verify(
    body: VerifyRequest, request: Request, response: Response, auth: AuthService = Depends(get_auth)
) -> Me:
    address, token = auth.verify(body.address, body.nonce, body.signature)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=auth.cookie_max_age,
        httponly=True,  # not readable by page scripts
        samesite="lax",  # not sent on cross-site POSTs
        secure=request.app.state.settings.environment == "production",
        path="/",
    )
    return Me(address=address)


@router.get("/me", response_model=Me)
async def me(wallet: str = Depends(current_wallet)) -> Me:
    return Me(address=wallet)


@router.post("/logout", dependencies=[Depends(require_trusted_origin)])
async def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"status": "signed_out"}
