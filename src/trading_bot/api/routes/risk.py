"""
Risk status endpoints for the Forex Trading Engine.

Provides read-only access to current risk status using the existing risk engine.
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/risk", tags=["risk"])


@router.get("/status", summary="Risk status", description="Get current risk engine status")
async def risk_status() -> dict:
    """Return current risk engine status."""
    from trading_bot._init import TRADING_MODE, TRADING_ENABLED, MAX_DAILY_LOSS, MAX_POSITION_SIZE, RISK_ENGINE_ENABLED
    from trading_bot.risk_controls import get_risk_limits, validate_trade_size
    from trading_bot.mt5.client import mt5_client
    
    # Get current daily PnL from risk tracking
    try:
        # Check if MT5 is connected for current positions
        positions_data = await mt5_client.positions()
        open_positions = len(positions_data) if positions_data else 0
    except Exception:
        open_positions = 0
    
    # Calculate current daily loss (simplified - in production would track from risk engine)
    from trading_bot.risk_controls import SimpleRiskEngine
    from trading_bot._init import Settings
    settings = Settings()
    risk_engine = SimpleRiskEngine(settings)
    daily_loss = risk_engine.daily_pnl
    
    limits = get_risk_limits()
    
    # Determine risk state
    if TRADING_MODE == "DEMO":
        risk_state = "demo_mode"
    elif not TRADING_ENABLED:
        risk_state = "trading_disabled"
    elif daily_loss >= MAX_DAILY_LOSS:
        risk_state = "daily_loss_limit_exceeded"
    else:
        risk_state = "operational"
    
    return {
        "trading_mode": limits["trading_mode"],
        "trading_enabled": limits["trading_enabled"],
        "risk_engine_enabled": limits["risk_engine_enabled"],
        "max_daily_loss": limits["max_daily_loss"],
        "max_position_size": limits["max_position_size"],
        "current_daily_loss": daily_loss,
        "open_positions": open_positions,
        "risk_state": risk_state,
    }