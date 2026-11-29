"""
Health check endpoints for the Forex Trading Engine.

Provides basic health status and system information.
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/", summary="Health check", description="Basic health check endpoint")
async def health_check() -> dict:
    """Return basic health status."""
    from trading_bot._init import TRADING_MODE, TRADING_ENABLED
    
    return {
        "status": "healthy",
        "trading_mode": TRADING_MODE,
        "trading_enabled": TRADING_ENABLED,
        "service": "Forex Trading Engine Phase 1",
    }


@router.get("/status", summary="Detailed status", description="Detailed system status")
async def detailed_status() -> dict:
    """Return detailed system status."""
    from trading_bot._init import (
        MAX_DAILY_LOSS, MAX_POSITION_SIZE, RISK_ENGINE_ENABLED
    )
    from trading_bot.risk_controls import get_risk_limits
    
    limits = get_risk_limits()
    
    return {
        "status": "operational",
        "trading_mode": limits["trading_mode"],
        "trading_enabled": limits["trading_enabled"],
        "max_daily_loss": limits["max_daily_loss"],
        "max_position_size": limits["max_position_size"],
        "risk_engine_enabled": limits["risk_engine_enabled"],
    }