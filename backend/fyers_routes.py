"""Fyers integration management endpoints — login URL, callback, token, status."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from database import get_current_user
from fyers_client import fyers_service

router = APIRouter(prefix="/api/fyers", tags=["fyers"])


class TokenPayload(BaseModel):
    access_token: str = Field(min_length=10)


class AuthCodePayload(BaseModel):
    auth_code: str = Field(min_length=4)


@router.get("/status")
async def status(_user: dict = Depends(get_current_user)):
    return await fyers_service.status()


@router.get("/login-url")
async def login_url(_user: dict = Depends(get_current_user)):
    url = fyers_service.generate_auth_url()
    if not url:
        raise HTTPException(
            status_code=500,
            detail="Fyers credentials missing. Set FYERS_APP_ID/SECRET_KEY/REDIRECT_URI in backend env.",
        )
    return {
        "auth_url": url,
        "redirect_uri": fyers_service.redirect_uri,
        "app_id": fyers_service.app_id,
        "instructions": (
            "1) Open the auth_url and log in to Fyers.\n"
            "2) After login, Fyers redirects to your redirect_uri with `?auth_code=XYZ` in the URL.\n"
            "3) Copy the auth_code value and POST it to /api/fyers/exchange-code, OR paste the daily access_token directly via /api/fyers/set-token."
        ),
    }


@router.post("/exchange-code")
async def exchange_code(payload: AuthCodePayload, _user: dict = Depends(get_current_user)):
    result = await fyers_service.exchange_auth_code(payload.auth_code)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=f"Token exchange failed: {result.get('error')}")
    return {"ok": True, "message": "Access token saved successfully."}


@router.post("/set-token")
async def set_token(payload: TokenPayload, _user: dict = Depends(get_current_user)):
    """Manually set the daily access token. Use this when the user generates token externally."""
    return await fyers_service.save_token(payload.access_token)


@router.delete("/token")
async def clear_token(_user: dict = Depends(get_current_user)):
    return await fyers_service.clear_token()
