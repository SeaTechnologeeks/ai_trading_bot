"""
FastAPI trading backend package.
Contains the application factory and configuration.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from trading_bot._init import validate

# Create FastAPI app
app = FastAPI(
    title="Forex Trading Engine - Phase 1",
    description="Safe Python trading backend with FastAPI and MT5 read-only connector",
    version="2.0.0",
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
)

# CORS configuration (restricted for security)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Validate settings on startup
_validate_errors = validate()
if _validate_errors:
    import warnings
    warnings.warn(f"Settings validation issues: {_validate_errors}", stacklevel=2)


def get_application() -> FastAPI:
    """Get the FastAPI application instance."""
    return app