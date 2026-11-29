"""
Walk-Forward Testing Framework.

Supports in-sample / out-of-sample / walk-forward testing with explicit
dataset partitioning. Critical constraint: must NOT optimize on same dataset
used for evaluation.

Architecture:
  Data → In-Sample Optimization → Out-of-Sample Validation → Walk-Forward Iteration
  All data flows downstream; never feeds back into optimization modules.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, NamedTuple, Optional, Tuple
import numpy as np


class WalkForwardResult(NamedTuple):
    """Result of a single walk-forward iteration."""
    iteration: int
    in_sample_start: datetime
    in_sample_end: datetime
    out_of_sample_start: datetime
    out_of_sample_end: datetime
    optimization_result: Dict[str, Any]  # Parameters found during IS optimization
    validation_metrics: Dict[str, float]  # Metrics from OOS validation
    performance_drop: float  # Difference between IS and OOS performance
    is_valid: bool  # Whether walk-forward pass passed
    notes: str


class WalkForwardIterator:
    """Iterator for walk-forward testing with explicit data partitioning.
    
    Supports configurable training/test windows with optional overlap.
    Critical: optimization on in-sample data must NOT use any data from
    the out-of-sample period.
    
    Walk-forward flow:
    1. Split data into in-sample (optimization) and out-of-sample (validation)
    2. Optimize strategy parameters on in-sample only
    3. Validate optimized parameters on out-of-sample data
    4. Record performance metrics
    5. Slide windows forward for next iteration
    """
    
    def __init__(
        self,
        train_ratio: float = 0.6,
        test_ratio: float = 0.4,
        step_forward: int = None,
        min_train_days: int = 50,
        min_test_days: int = 20,
        overlap_pct: float = 0.0,
    ) -> None:
        """Initialize walk-forward iterator.
        
        Args:
            train_ratio: Fraction of data for in-sample optimization (0.0-1.0)
            test_ratio: Fraction of data for out-of-sample validation (0.0-1.0)
            step_forward: How many bars to advance each iteration;
                          defaults to test_ratio * total_bars
            min_train_days: Minimum in-sample window size in days
            min_test_days: Minimum out-of-sample window size in days
            overlap_pct: Percentage overlap between consecutive train windows (0.0-1.0)
        """
        if train_ratio + test_ratio > 1.0:
            raise ValueError("train_ratio + test_ratio must not exceed 1.0")
        
        self.train_ratio = train_ratio
        self.test_ratio = test_ratio
        self.step_forward = step_forward
        self.min_train_days = min_train_days
        self.min_test_days = min_test_days
        self.overlap_pct = overlap_pct
    
    def calculate_windows(
        self,
        total_bars: int,
        start_idx: int = 0,
    ) -> Tuple[int, int, int, int]:
        """Calculate in-sample and out-of-sample window boundaries.
        
        Returns:
            (is_start, is_end, oos_start, oos_end) indices into data array
        """
        # Calculate window sizes
        train_size = int(total_bars * self.train_ratio)
        test_size = int(total_bars * self.test_ratio)
        
        # Apply step forward if specified
        if self.step_forward is not None:
            step = self.step_forward
        else:
            # Default step: advance by test portion, with optional overlap
            step = int(test_size * (1 - self.overlap_pct))
        
        # Calculate boundaries
        is_start = start_idx
        is_end = min(is_start + train_size, total_bars - self.min_test_days)
        oos_start = is_end
        oos_end = min(oos_start + test_size, total_bars)
        
        # Enforce minimum sizes
        actual_test_size = oos_end - oos_start
        if actual_test_size < self.min_test_days:
            # Adjust is_end to ensure minimum test size
            is_end = total_bars - self.min_test_days
            oos_start = is_end
            oos_end = min(oos_start + test_size, total_bars)
        
        actual_train_size = is_end - is_start
        if actual_train_size < self.min_train_days:
            # Not enough data for valid walk-forward
            return None
        
        return (is_start, is_end, oos_start, oos_end)
    
    def iterate(
        self,
        data: np.ndarray,
        optimize_fn,
        validate_fn,
        start_idx: int = 0,
        max_iterations: int = None,
    ) -> List[WalkForwardResult]:
        """Run walk-forward optimization and validation.
        
        Critical constraint: optimize_fn receives ONLY in-sample data.
        validate_fn receives ONLY out-of-sample data with optimized params.
        
        Args:
            data: Full price/indicator array for walk-forward testing
            optimize_fn: Callback(is_data, oos_data_span) -> optimized_params
                       Receives in-sample data slice; must NOT see OOS data
            validate_fn: callback(params, oos_data) -> metrics_dict
                       Receives optimized params and out-of-sample data
            start_idx: Starting index in data array
            max_iterations: Maximum number of walk-forward iterations
            
        Returns:
            List of WalkForwardResult, one per iteration
        """
        results = []
        total_bars = len(data)
        
        if max_iterations is None:
            # Calculate maximum possible iterations
            train_size = int(total_bars * self.train_ratio)
            test_size = int(total_bars * self.test_ratio)
            if step_forward := self.step_forward or int(test_size * 0.5):
                max_iterations = max(1, (total_bars - train_size - test_size) // step_size + 1)
            else:
                max_iterations = 1
        
        for iteration in range(max_iterations):
            # Calculate window boundaries
            window = self.calculate_windows(total_bars, start_idx + iteration * (self.step_forward or 1))
            
            if window is None:
                # Not enough data for this iteration; stop
                break
            
            is_start, is_end, oos_start, oos_end = window
            
            # Sanity check: ensure we have valid windows
            if is_end > total_bars or oos_end > total_bars:
                break
            
            # Extract data slices - CRITICAL: optimize gets IS only, validate gets OOS only
            is_data = data[is_start:is_end]
            oos_data = data[oos_start:oos_end]
            
            # Step 1: Optimize on in-sample data ONLY
            # optimize_fn must NOT have access to oos_data
            try:
                optimized_params = optimize_fn(is_data)
            except Exception as e:
                results.append(WalkForwardResult(
                    iteration=iteration,
                    in_sample_start=datetime.now(),
                    in_sample_end=datetime.now(),
                    out_of_sample_start=datetime.now(),
                    out_of_sample_end=datetime.now(),
                    optimization_result={},
                    validation_metrics={},
                    performance_drop=float('inf'),
                    is_valid=False,
                    notes=f"Optimization failed: {str(e)}",
                ))
                continue
            
            # Step 2: Validate on out-of-sample data ONLY
            # validate_fn receives optimized params and OOS data
            try:
                validation_metrics = validate_fn(optimized_params, oos_data)
            except Exception as e:
                results.append(WalkForwardResult(
                    iteration=iteration,
                    in_sample_start=datetime.now(),
                    in_sample_end=datetime.now(),
                    out_of_sample_start=datetime.now(),
                    out_of_sample_end=datetime.now(),
                    optimization_result=optimized_params,
                    validation_metrics={},
                    performance_drop=float('inf'),
                    is_valid=False,
                    notes=f"Validation failed: {str(e)}",
                ))
                continue
            
            # Step 3: Calculate performance drop (IS vs OOS)
            # IS performance would be from optimize_fn result; OOS from validate_fn
            # If optimize_fn didn't return IS metrics, we compute a drop indicator
            is_perf = optimized_params.get("is_performance", 0.0)
            oos_perf = validation_metrics.get("performance_metric", 0.0)
            performance_drop = is_perf - oos_perf if is_perf and oos_perf else 0.0
            
            # Step 4: Determine validity
            is_valid = (
                performance_drop >= 0  # No overfitting (OOS not worse than expected)
                and validation_metrics.get("min_metric", 0) > 0  # Minimum quality threshold
                and len(oos_data) >= self.min_test_days  # Adequate OOS data
            )
            
            results.append(WalkForwardResult(
                iteration=iteration,
                in_sample_start=self._idx_to_datetime(data, is_start),
                in_sample_end=self._idx_to_datetime(data, is_end),
                out_of_sample_start=self._idx_to_datetime(data, oos_start),
                out_of_sample_end=self._idx_to_datetime(data, oos_end),
                optimization_result=optimized_params,
                validation_metrics=validation_metrics,
                performance_drop=performance_drop,
                is_valid=is_valid,
                notes=f"IS:{is_end-is_start} bars, OOS:{oos_end-oos_start} bars, drop:{performance_drop:.3f}",
            ))
        
        return results
    
    def _idx_to_datetime(self, data: np.ndarray, idx: int) -> datetime:
        """Convert data index to datetime (placeholder - depends on data format)."""
        # This would need actual timestamp data
        # For now return a placeholder
        return datetime.now()
    
    def get_summary(self, results: List[WalkForwardResult]) -> Dict[str, Any]:
        """Get summary statistics from walk-forward results.
        
        Args:
            results: List of WalkForwardResult from iterate()
            
        Returns:
            Dict with summary statistics
        """
        if not results:
            return {"message": "No walk-forward results to summarize"}
        
        valid_count = sum(1 for r in results if r.is_valid)
        total_count = len(results)
        
        # Performance drop statistics
        drops = [r.performance_drop for r in results if r.performance_drop != float('inf')]
        avg_drop = sum(drops) / len(drops) if drops else 0.0
        max_drop = max(drops) if drops else 0.0
        min_drop = min(drops) if drops else 0.0
        
        # Validation metrics aggregation
        metric_keys = set()
        for r in results:
            metric_keys.update(r.validation_metrics.keys())
        
        avg_metrics: Dict[str, float] = {}
        for key in metric_keys:
            values = [r.validation_metrics.get(key, 0.0) for r in results if key in r.validation_metrics]
            avg_metrics[key] = sum(values) / len(values) if values else 0.0
        
        return {
            "total_iterations": total_count,
            "valid_iterations": valid_count,
            "valid_rate": valid_count / total_count if total_count > 0 else 0.0,
            "average_performance_drop": round(avg_drop, 4),
            "max_performance_drop": round(max_drop, 4),
            "min_performance_drop": round(min_drop, 4),
            "average_validation_metrics": {k: round(v, 4) for k, v in avg_metrics.items()},
            "all_passed": all(r.is_valid for r in results),
        }