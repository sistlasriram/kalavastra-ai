"""Real out-of-sample time-series forecasting & evaluation metrics (MAE, RMSE, MAPE)."""

from typing import Any, Dict, List
import numpy as np


def evaluate_and_forecast(values: List[float], horizon: int = 3) -> Dict[str, Any]:
    """
    Fit linear trend + seasonal anchor on historical monthly units and run
    a real holdout backtest (last `horizon` months) to compute MAE, RMSE, MAPE.
    """
    y = np.asarray(values, dtype=float)
    n = len(y)
    if n < 6:
        raise ValueError("At least 6 historical observations are required for evaluation.")

    # Holdout backtest on last 3 points using earlier points
    split = n - min(3, n // 3)
    train_y = y[:split]
    test_y = y[split:]
    tx = np.arange(len(train_y), dtype=float)
    slope_bt, intercept_bt = np.polyfit(tx, train_y, 1)

    preds_bt = []
    for i in range(len(test_y)):
        idx = split + i
        trend_val = slope_bt * idx + intercept_bt
        seasonal_anchor = float(train_y[idx % len(train_y)])
        preds_bt.append(max(1.0, 0.65 * trend_val + 0.35 * seasonal_anchor))

    preds_bt_arr = np.asarray(preds_bt, dtype=float)
    errors = np.abs(test_y - preds_bt_arr)
    mae = round(float(np.mean(errors)), 2)
    rmse = round(float(np.sqrt(np.mean((test_y - preds_bt_arr) ** 2))), 2)
    mape = round(float(np.mean(errors / np.maximum(test_y, 1.0)) * 100.0), 2)

    # Full fit on all historical points for future projection
    x_full = np.arange(n, dtype=float)
    slope_full, intercept_full = np.polyfit(x_full, y, 1)
    fitted = slope_full * x_full + intercept_full
    std_err = float(np.std(y - fitted))

    future = []
    for step in range(1, horizon + 1):
        trend_val = slope_full * (n - 1 + step) + intercept_full
        seasonal_anchor = float(y[(step - 1) % n])
        blended = max(15, int(round(0.65 * trend_val + 0.35 * seasonal_anchor)))
        future.append(blended)

    return {
        "mae": mae,
        "rmse": rmse,
        "mape_pct": mape,
        "std_err": round(std_err, 2),
        "slope_per_month": round(float(slope_full), 2),
        "future_units": future,
        "model_type": "LinearTrend + SeasonalAnchor (NumPy OLS Backtested)",
    }
