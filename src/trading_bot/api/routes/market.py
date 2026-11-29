"""
Market data endpoints for the Forex Trading Engine.

Provides read-only access to EURUSD market data via MT5 connector.
"""

from fastapi import APIRouter, HTTPException, Path

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/EURUSD", summary="EURUSD symbol info", description="Get EURUSD symbol information")
async def symbol_info() -> dict:
    """Return EURUSD symbol information from MT5 connector."""
    from trading_bot.mt5.client import mt5_client
    
    try:
        info = await mt5_client.symbol_info("EURUSD")
        if info is None:
            raise HTTPException(status_code=503, detail="EURUSD symbol data unavailable")
        
        return {
            "symbol": "EURUSD",
            "bid": info.get("bid"),
            "ask": info.get("ask"),
            "spread": info.get("spread"),
            "spread_pips": info.get("spread_pips"),
            "digits": info.get("digits"),
            "point": info.get("point"),
            "time": info.get("time"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"MT5 error: {str(e)}")


@router.get("/EURUSD/tick", summary="EURUSD latest tick", description="Get the latest EURUSD tick")
async def latest_tick() -> dict:
    """Return the latest EURUSD tick from MT5 connector."""
    from trading_bot.mt5.client import mt5_client
    
    try:
        tick = await mt5_client.tick("EURUSD")
        if tick is None:
            raise HTTPException(status_code=503, detail="EURUSD tick data unavailable")
        
        return {
            "symbol": "EURUSD",
            "bid": tick.get("bid"),
            "ask": tick.get("ask"),
            "time": tick.get("time"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"MT5 error: {str(e)}")


@router.get("/EURUSD/candles", summary="EURUSD candle data", description="Get EURUSD candle data with specified timeframe and count")
async def candle_data(
    timeframe: str = "H1",
    count: int = 100
) -> dict:
    """Return EURUSD candle data.
    
    Supported timeframes: M1, M5, M15, M30, H1, H4, D1
    """
    from trading_bot.mt5.client import mt5_client
    from datetime import datetime, timezone
    
    # Validate timeframe
    valid_timeframes = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]
    if timeframe not in valid_timeframes:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid timeframe. Valid options: {', '.join(valid_timeframes)}"
        )
    
    try:
        candles = await mt5_client.candles("EURUSD", timeframe, count)
        if candles is None:
            raise HTTPException(status_code=503, detail="EURUSD candle data unavailable")
        
        # Format candles with timezone-aware timestamps
        formatted_candles = []
        for candle in candles:
            # Convert timestamp to ISO format with timezone
            ts = candle.get("timestamp", 0)
            dt = datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None
            
            formatted_candles.append({
                "timestamp": dt.isoformat() if dt else None,
                "open": candle.get("open"),
                "high": candle.get("high"),
                "low": candle.get("low"),
                "close": candle.get("close"),
                "volume": candle.get("volume"),
                "spread": candle.get("spread"),
            })
        
        return {
            "symbol": "EURUSD",
            "timeframe": timeframe,
            "count": len(formatted_candles),
            "candles": formatted_candles,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"MT5 error: {str(e)}")