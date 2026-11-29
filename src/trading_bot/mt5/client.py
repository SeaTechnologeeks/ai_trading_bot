"""
MT5 Read-Only Client Connector.

Provides read-only access to MetaTrader 5 market data and account information.
CRITICAL SAFETY:
- Never exposes order execution functionality
- Fails safely if MT5 is unavailable
- All methods are read-only
- No trade placement capabilities
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import MetaTrader5 as mt5

from trading_bot._init import TRADING_MODE, TRADING_ENABLED

logger = logging.getLogger(__name__)


class MT5Client:
    """Read-only MT5 connector for market data and account info."""

    def __init__(self) -> None:
        self._connected: bool = False
        self._initialized: bool = False

    async def connect(self) -> bool:
        """Attempt to connect to MT5 terminal.

        Returns True if connection successful, False otherwise.
        Never raises exception - always fails safely.
        """
        try:
            # Run synchronous mt5.initialize() in thread pool
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, mt5.initialize)

            if result:
                self._initialized = True
                self._connected = True
                logger.info("MT5 terminal initialized successfully")
                return True
            else:
                error_code = mt5.last_error()
                logger.warning(f"MT5 initialization failed: {error_code}")
                self._connected = False
                return False
        except Exception as e:
            logger.error(f"MT5 connection error: {e}")
            self._connected = False
            return False

    async def disconnect(self) -> None:
        """Safely disconnect from MT5."""
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, mt5.shutdown)
            self._connected = False
            self._initialized = False
            logger.info("MT5 connection closed")
        except Exception as e:
            logger.error(f"Error during MT5 shutdown: {e}")

    async def account_info(self) -> Optional[Dict[str, Any]]:
        """Get MT5 account information (read-only).

        Returns None if MT5 unavailable or not connected.
        """
        if not self._connected or not self._initialized:
            try:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, mt5.initialize)
                self._connected = True
                self._initialized = True
            except Exception:
                return None

        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, mt5.account_info)
            if result is None:
                return None

            # Convert named tuple to dict with safe fields only
            return {
                "login": result.login,
                "server": result.server,
                "balance": result.balance,
                "equity": result.equity,
                "margin": result.margin,
                "free_margin": result.free_margin,
                "margin_level": result.margin_level,
                "profit": result.profit,
                "currency": result.currency if hasattr(result, 'currency') else "USD",
            }
        except Exception as e:
            logger.error(f"Error getting MT5 account info: {e}")
            return None

    async def symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get symbol information (read-only).

        Args:
            symbol: Trading symbol (e.g., "EURUSD")
        """
        if not self._connected or not self._initialized:
            # Try to initialize if not connected
            try:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, mt5.initialize)
                self._connected = True
                self._initialized = True
            except Exception:
                return None

        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, mt5.symbol_info, symbol)
            if result is None:
                logger.warning(f"MT5 symbol_info returned None for {symbol}")
                return None

            # Convert to dict with required fields
            return {
                "symbol": symbol,
                "bid": result.bid,
                "ask": result.ask,
                "spread": result.spread,
                "spread_pips": getattr(result, 'spread_pips', None),
                "digits": result.digits,
                "point": result.point,
                "time": result.time,
            }
        except Exception as e:
            logger.error(f"Error getting MT5 symbol info for {symbol}: {e}")
            return None

    async def tick(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get latest tick for symbol (read-only).

        Args:
            symbol: Trading symbol (e.g., "EURUSD")
        """
        if not self._connected or not self._initialized:
            return None

        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, mt5.symbol_tick, symbol)
            if result is None:
                return None

            return {
                "symbol": symbol,
                "bid": result.bid,
                "ask": result.ask,
                "time": result.time,
            }
        except Exception as e:
            logger.error(f"Error getting MT5 tick for {symbol}: {e}")
            return None

    async def candles(
        self,
        symbol: str,
        timeframe: str,
        count: int = 100
    ) -> Optional[List[Dict[str, Any]]]:
        """Get candle data for symbol (read-only).

        Args:
            symbol: Trading symbol (e.g., "EURUSD")
            timeframe: Timeframe (M1, M5, M15, M30, H1, H4, D1)
            count: Number of candles to retrieve
        """
        if not self._connected or not self._initialized:
            return None

        # Validate timeframe
        valid_timeframes = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]
        if timeframe not in valid_timeframes:
            logger.warning(f"Invalid timeframe requested: {timeframe}")
            return None

        try:
            # Map timeframe strings to MT5 timeframe constants
            timeframe_map = {
                "M1": mt5.TIMEFRAME_M1,
                "M5": mt5.TIMEFRAME_M5,
                "M15": mt5.TIMEFRAME_M15,
                "M30": mt5.TIMEFRAME_M30,
                "H1": mt5.TIMEFRAME_H1,
                "H4": mt5.TIMEFRAME_H4,
                "D1": mt5.TIMEFRAME_D1,
            }

            mt5_timeframe = timeframe_map.get(timeframe, mt5.TIMEFRAME_H1)

            loop = asyncio.get_event_loop()
            rates = await loop.run_in_executor(
                None,
                mt5.copy_rates_from_pos,
                symbol,
                mt5_timeframe,
                0,
                count,
            )

            if rates is None or len(rates) == 0:
                return None

            # Format candles with timezone-aware timestamps
            formatted_candles = []
            for candle in rates:
                ts = candle[0]  # timestamp in seconds
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)

                formatted_candles.append({
                    "timestamp": dt.isoformat(),
                    "open": candle[1],
                    "high": candle[2],
                    "low": candle[3],
                    "close": candle[4],
                    "volume": candle[5],
                    "spread": candle[6] if len(candle) > 6 else 0,
                })

            return formatted_candles

        except Exception as e:
            logger.error(f"Error getting MT5 candles for {symbol}: {e}")
            return None