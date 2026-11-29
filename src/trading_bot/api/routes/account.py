"""
Account endpoints for the Forex Trading Engine.

Provides read-only access to MT5 account information.
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/", summary="Account information", description="Get MT5 account information (read-only)")
async def account_info() -> dict:
    """Return account information from MT5 connector."""
    from trading_bot.mt5.client import mt5_client
    
    try:
        account = await mt5_client.account_info()
        if account is None:
            raise HTTPException(status_code=503, detail="MT5 account data unavailable")
        
        # Return only safe fields - never expose passwords or credentials
        return {
            "login": account.get("login"),
            "server": account.get("server"),
            "balance": account.get("balance"),
            "equity": account.get("equity"),
            "margin": account.get("margin", 0.0),
            "free_margin": account.get("free_margin", 0.0),
            "margin_level": account.get("margin_level", 0.0),
            "profit": account.get("profit", 0.0),
            "currency": account.get("currency", "USD"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"MT5 error: {str(e)}")