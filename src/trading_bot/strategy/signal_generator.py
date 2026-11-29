"""
Signal Generation Layer.

Converts a confirmed setup (from EntryConfirmation) into a structured trade signal.
Consumes outputs from the existing architecture:
  - Market Structure (ZoneDetectionResult)
  - Zone Quality (ZoneQualityFeatures)
  - FVG / Order Block information (FVG, OrderBlock)
  - Entry Confirmation (EntryConfirmationResult)

The signal contains:
  - signal validity/status
  - direction (BUY/SELL)
  - entry price (zone proximal boundary)
  - zone ID
  - zone type (PV/CP)
  - timeframe
  - symbol
  - confirmation metadata (composite score, trend alignment, quality score, etc.)
  - confluence metadata (FVG/OB presence)
  - reasons (list of textual justifications)

No SL/TP rules are invented — they remain handled by the risk engine.
No live trading is enabled — TRADING_ENABLED stays false.
"""

from __future__ import annotations

from typing import NamedTuple, Dict, Any, List, Optional

from .entry_confirmation import (
    EntryConfirmationResult,
    ConfirmationStatus,
    ZoneDirection,
)
from ..types import TradeSide


class GeneratedSignal(NamedTuple):
    """Structured signal generated from a confirmed setup."""
    is_valid: bool                    # Whether the signal is valid (confirmed setup)
    side: TradeSide                   # BUY or SELL
    entry_price: float                # Suggested entry price (zone proximal)
    zone_id: str                      # Source zone identifier
    zone_type: str                    # "PV" or "CP"
    timeframe: str                    # Timeframe of the confirming zone
    symbol: str                       # Instrument symbol
    confirmation_metadata: Dict[str, Any]  # Additional confirmation details
    confluence_metadata: Dict[str, Any]  # Confluence details (FVG/OB)
    reasons: List[str]                # Human-readable justification chain


def generate_signal(
    entry_conf: EntryConfirmationResult,
) -> GeneratedSignal:
    """
    Generate a signal from an entry confirmation result.

    Args:
        entry_conf: Result from EntryConfirmation layer

    Returns:
        GeneratedSignal with all required information.
    """
    # Determine if the signal is valid (confirmed and has a signal)
    is_valid = entry_conf.status == ConfirmationStatus.CONFIRMED and entry_conf.signal is not None

    if is_valid and entry_conf.signal is not None:
        # Extract information from the confirmed signal
        signal = entry_conf.signal
        # Convert ZoneDirection to TradeSide:
        #   DEMAND zone -> BUY (we expect price to go up from demand zone)
        #   SUPPLY zone -> SELL (we expect price to go down from supply zone)
        if signal.side == ZoneDirection.DEMAND:
            side = TradeSide.BUY
        elif signal.side == ZoneDirection.SUPPLY:
            side = TradeSide.SELL
        else:
            # This should not happen, but default to BUY for safety
            side = TradeSide.BUY

        entry_price = signal.entry_price
        zone_id = signal.zone_id
        zone_type = signal.zone_type  # Already "PV" or "CP"
        timeframe = signal.timeframe
        symbol = entry_conf.symbol
    else:
        # For invalid signals, we still return a signal with default values
        # but mark it as invalid.
        side = TradeSide.BUY  # Arbitrary, won't be used when is_valid=False
        entry_price = 0.0
        zone_id = ""
        zone_type = ""
        timeframe = ""
        symbol = entry_conf.symbol

    # Confirmation metadata: details from the EntryConfirmationResult
    confirmation_metadata: Dict[str, Any] = {
        "composite_score": entry_conf.composite_score,
        "trend_alignment": entry_conf.trend_alignment,
        "htf_direction": entry_conf.htf_direction.name,
        "zone_quality_tier": entry_conf.zone_quality_tier,
        "zone_quality_score": entry_conf.zone_quality_score,
    }

    # Confluence metadata: FVG and OB presence
    confluence_metadata: Dict[str, Any] = {
        "fvg_confluence": entry_conf.fvg_confluence,
        "ob_confluence": entry_conf.ob_confluence,
    }

    # Reasons: human-readable justification chain from EntryConfirmationResult
    reasons: List[str] = entry_conf.reasons

    return GeneratedSignal(
        is_valid=is_valid,
        side=side,
        entry_price=entry_price,
        zone_id=zone_id,
        zone_type=zone_type,
        timeframe=timeframe,
        symbol=symbol,
        confirmation_metadata=confirmation_metadata,
        confluence_metadata=confluence_metadata,
        reasons=reasons,
    )


# Alias for backward compatibility or if preferred
def generate_signals(
    entry_conf_list: List[EntryConfirmationResult],
) -> List[GeneratedSignal]:
    """
    Generate signals for a list of entry confirmation results.

    Args:
        entry_conf_list: List of EntryConfirmationResult objects

    Returns:
        List of GeneratedSignal objects.
    """
    return [generate_signal(entry_conf) for entry_conf in entry_conf_list]