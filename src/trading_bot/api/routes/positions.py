"""
Position endpoints for the Forex Trading Engine.

Provides read-only access to currently open MT5 positions.
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/positions", tags=["positions"])


@router.get("/", summary="Open positions", description="Get currently open MT5 positions (read-only)")
async def open_positions() -> dict:
    """Return currently open MT5 positions."""
    from trading_bot.mt5.client import mt5_client
    
    try:
        positions = await mt5_client.positions()
        if positions is None:
            return {
                "symbol": "EURUSD",
                "positions": [],
                "count": 0,
            }
        
        # Format positions for response
        formatted_positions = []
        for pos in positions:
            formatted_positions.append({
                "ticket": pos.get("ticket"),
                "symbol": pos.get("symbol"),
                "volume": pos.get("volume"),
                "price_open": pos.get("price_open"),
                "price_current": pos.get("price_current"),
                "profit": pos.get("profit"),
                "swap": pos.get("swap"),
                "commission": pos.get("commission"),
                "magic": pos.get("magic"),
                "comment": pos.get("comment"),
                "time_open": pos.get("time_open"),
            })
        
        return {
            "symbol": "EURUSD",
            "positions": formatted_positions,
            "count": len(formatted_positions),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"MT5 error: {str(e)}")