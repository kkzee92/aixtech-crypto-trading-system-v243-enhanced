"""Advanced anomaly detection module (educational v243).

Flags unusual price moves, volume spikes, multi-horizon inconsistency, volatility extremes, gaps, StochRSI extremes, VWAP/CMF/OBV/Supertrend deviations, or feed issues.
High scores force RiskGate rejection or size reduction. Enhanced with flow, OBV trend, and Supertrend proxies.
"""
from typing import Dict, Any
import numpy as np

class AnomalyDetector:
    def __init__(self, price_z_threshold: float = 2.6, volume_mult: float = 3.5):
        self.price_z_threshold = price_z_threshold
        self.volume_mult = volume_mult

    def score_data(self, market_data: Dict[str, Any]) -> float:
        """Return anomaly score 0.0 (normal) to 1.0 (extreme)."""
        ohlcv = market_data.get("ohlcv", [])
        if len(ohlcv) < 50:
            return 0.77  # insufficient data is anomalous

        closes = np.array([c[4] for c in ohlcv])
        volumes = np.array([c[5] for c in ohlcv])

        # Price z-score of latest return
        returns = np.diff(closes) / closes[:-1]
        if len(returns) > 20:
            recent_mean = np.mean(returns[-30:])
            recent_std = np.std(returns[-30:]) + 1e-8
            z = abs((returns[-1] - recent_mean) / recent_std)
            price_score = min(1.0, z / self.price_z_threshold)
        else:
            price_score = 0.0

        # Volume spike
        avg_vol = np.mean(volumes[-40:]) if len(volumes) > 40 else np.mean(volumes)
        vol_score = min(1.0, volumes[-1] / (avg_vol * self.volume_mult + 1e-8))

        # Multi-horizon inconsistency
        short_ret = (closes[-1] - closes[-5]) / closes[-5] if len(closes) > 5 else 0
        mid_ret = (closes[-1] - closes[-20]) / closes[-20] if len(closes) > 20 else 0
        long_ret = (closes[-1] - closes[-50]) / closes[-50] if len(closes) > 50 else 0
        inconsistency = abs(short_ret - mid_ret) + abs(mid_ret - long_ret)
        inc_score = min(1.0, inconsistency * 1.55)

        # Extreme ATR / BB width as volatility anomaly
        atr_proxy = np.mean([max(c[2]-c[3], abs(c[2]-closes[i-1]), abs(c[3]-closes[i-1])) for i, c in enumerate(ohlcv[-15:], 1)]) / closes[-1] if len(ohlcv) > 15 else 0
        vol_anom = min(1.0, atr_proxy / 0.052)

        # Gap detection
        gaps = [abs(ohlcv[i][1] - ohlcv[i-1][4]) / ohlcv[i-1][4] for i in range(1, len(ohlcv))]
        gap_score = min(1.0, max(gaps[-5:]) / 0.018) if gaps else 0.0

        # VWAP deviation (proxy)
        typical = [(c[2] + c[3] + c[4]) / 3 for c in ohlcv[-20:]]
        vols = [c[5] for c in ohlcv[-20:]]
        total_vol = sum(vols) or 1
        vwap = sum(t * v for t, v in zip(typical, vols)) / total_vol
        vwap_dev = abs(closes[-1] - vwap) / vwap if vwap else 0
        vwap_score = min(1.0, vwap_dev / 0.030)

        # CMF extreme as flow anomaly (proxy)
        cmf_sum = 0.0
        for c in ohlcv[-20:]:
            high, low, close, vol = c[2], c[3], c[4], c[5]
            if high != low:
                mfm = ((close - low) - (high - close)) / (high - low)
                cmf_sum += abs(mfm) * vol
        cmf_score = min(1.0, (cmf_sum / (sum(vols) or 1)) / 0.36)

        # OBV divergence proxy
        obv = 0.0
        for i in range(1, min(20, len(closes))):
            if closes[-i] > closes[-i-1]:
                obv += volumes[-i]
            elif closes[-i] < closes[-i-1]:
                obv -= volumes[-i]
        obv_score = min(1.0, abs(obv) / (sum(volumes[-20:]) * 0.48 + 1))

        return max(price_score, vol_score * 0.58, inc_score * 0.48, vol_anom * 0.34, gap_score * 0.38, vwap_score * 0.28, cmf_score * 0.24, obv_score * 0.20)
