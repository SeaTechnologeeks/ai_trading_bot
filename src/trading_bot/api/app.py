"""
FastAPI trading backend main application.
Phase 1: Read-only MT5 connector with health, account, market data, positions, and risk status endpoints.
"""

from fastapi import FastAPI, HTTPException, Path as PathParam
from fastapi.responses import JSONResponse
from typing import Optional

from trading_bot._init import TRADING_MODE, TRADING_ENABLED, MAX_DAILY_LOSS, MAX_POSITION_SIZE, RISK_ENGINE_ENABLED, validate
from trading_bot.api.health import health_router
from trading_bot.api.account import account_router
from trading_bot.api.market import market_router
from trading_bot.api.positions import positions_router
from trading_bot.api.risk import risk_router

# Create main FastAPI app
app = FastAPI(
    title="Forex Trading Engine - Phase 1",
    description="Safe Python trading backend with FastAPI and MT5 read-only connector",
    version="2.0.0",
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
)

# Include routers
app.include_router(health_router, prefix="/api/v1", tags=["health"])
app.include_router(account_router, prefix="/api/v1", tags=["account"])
app.include_router(market_router, prefix="/api/v1", tags=["market"])
app.include_router(positions_router, prefix="/api/v1", tags=["positions"])
app.include_router(risk_router, prefix="/api/v1", tags=["risk"])


@app.get("/", include_in_schema=False)
async def root() -> JSONResponse:
    """Root endpoint - development info."""
    return JSONResponse(
        content={
            "message": "Forex Trading Engine Phase 1",
            "status": "operational",
            "trading_mode": TRADING_MODE,
            "trading_enabled": TRADING_ENABLED,
            "documentation": "/api/v1/docs",
        },
        status_code=200,
    )


@app.get("/health", include_in_schema=False)
async def health_check() -> JSONResponse:
    """Simple health check."""
    return JSONResponse(
        content={
            "status": "healthy",
            "trading_mode": TRADING_MODE,
            "trading_enabled": TRADING_ENABLED,
        },
        status_code=200,
    )


@app.on_event("startup")
async def startup_event() -> None:
    """Initialize application on startup."""
    # Validate settings
    errors = validate()
    if errors:
        import warnings
        warnings.warn(f"Settings validation: {errors}", stacklevel=2)
    
    # Initialize MT5 connector (will fail safely if unavailable)
    from trading_bot.mt5.client import mt5_client
    try:
        await mt5_client.connect()
    except Exception as e:
        import warnings
        warnings.warn(f"MT5 initialization: {e}", stacklevel=2)
    
    # Reset daily PnL
    from trading_bot.risk_controls import SimpleRiskEngine
    from trading_bot._init import Settings
    settings = Settings()
    risk_engine = SimpleRiskEngine(settings)
    risk_engine.reset_daily()
```