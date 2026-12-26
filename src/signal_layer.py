"""Signal Layer: Asset-class aware multi-factor adaptive signal generation (educational v243).

Supports multi-horizon trend (EMA), momentum (MACD/StochRSI), volatility (Bollinger/ATR), regime (ADX-proxy/Supertrend), VWAP proxy, CMF proxy, OBV proxy with trend, mean-reversion.
All signals are suggestions only — must pass RiskGate. Enhanced confluence scoring, adaptive thresholds, Supertrend proxy, and asset-class specific rules.
"""
from typing import Dict, Any, List
import numpy as np

class SignalGenerator:
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.rsi_period = self.config.get("rsi_period", 14)
        self.ema_fast = self.config.get("ema_fast", 12)
        self.ema_slow = self.config.get("ema_slow", 26)
        self.ema_long = self.config.get("ema_long", 50)
        self.ema_very_long = self.config.get("ema_very_long", 100)
        self.bb_period = self.config.get("bb_period", 20)
        self.stoch_period = self.config.get("stoch_period", 14)
        self.cmf_period = self.config.get("cmf_period", 20)

    def _rsi(self, closes: List[float], period: int = 14) -> float:
        if len(closes) < period + 1:
            return 50.0
        deltas = np.diff(closes[-period-1:])
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        avg_gain = np.mean(gains) if np.any(gains) else 0
        avg_loss = np.mean(losses) if np.any(losses) else 1e-8
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    def _ema(self, closes: List[float], period: int) -> float:
        if len(closes) < period:
            return closes[-1] if closes else 0.0
        k = 2 / (period + 1)
        ema = closes[0]
        for price in closes[1:]:
            ema = price * k + ema * (1 - k)
        return ema

    def _macd(self, closes: List[float]) -> Dict[str, float]:
        ema12 = self._ema(closes, 12)
        ema26 = self._ema(closes, 26)
        macd_line = ema12 - ema26
        signal = self._ema([macd_line] * 9, 9)
        return {"macd": macd_line, "signal": signal, "hist": macd_line - signal}

    def _bollinger(self, closes: List[float], period: int = 20) -> Dict[str, float]:
        if len(closes) < period:
            return {"upper": closes[-1]*1.02, "middle": closes[-1], "lower": closes[-1]*0.98}
        window = closes[-period:]
        middle = np.mean(window)
        std = np.std(window) or 1e-8
        return {"upper": middle + 2*std, "middle": middle, "lower": middle - 2*std}

    def _stoch_rsi(self, closes: List[float], period: int = 14) -> float:
        if len(closes) < period * 2:
            return 50.0
        rsi_vals = []
        for i in range(period, len(closes)):
            rsi_vals.append(self._rsi(closes[:i+1], period))
        if not rsi_vals:
            return 50.0
        recent = rsi_vals[-period:]
        min_rsi = min(recent)
        max_rsi = max(recent)
        if max_rsi == min_rsi:
            return 50.0
        return 100 * (rsi_vals[-1] - min_rsi) / (max_rsi - min_rsi)

    def _vwap_proxy(self, ohlcv: List) -> float:
        if len(ohlcv) < 20:
            return ohlcv[-1][4] if ohlcv else 0.0
        typical = [(c[2] + c[3] + c[4]) / 3 for c in ohlcv[-20:]]
        vols = [c[5] for c in ohlcv[-20:]]
        total_vol = sum(vols) or 1
        return sum(t * v for t, v in zip(typical, vols)) / total_vol

    def _cmf_proxy(self, ohlcv: List, period: int = 20) -> float:
        """Chaikin Money Flow proxy: volume-weighted accumulation/distribution."""
        if len(ohlcv) < period:
            return 0.0
        mfv_sum = 0.0
        vol_sum = 0.0
        for c in ohlcv[-period:]:
            high, low, close, vol = c[2], c[3], c[4], c[5]
            if high == low:
                mfm = 0.0
            else:
                mfm = ((close - low) - (high - close)) / (high - low)
            mfv_sum += mfm * vol
            vol_sum += vol
        return mfv_sum / (vol_sum or 1)

    def _obv_proxy(self, ohlcv: List) -> float:
        """On-Balance Volume proxy over recent bars with simple trend."""
        if len(ohlcv) < 10:
            return 0.0
        closes = [c[4] for c in ohlcv]
        volumes = [c[5] for c in ohlcv]
        obv = 0.0
        for i in range(1, min(20, len(closes))):
            if closes[-i] > closes[-i-1]:
                obv += volumes[-i]
            elif closes[-i] < closes[-i-1]:
                obv -= volumes[-i]
        return obv

    def _obv_trend(self, ohlcv: List) -> bool:
        """Simple OBV rising trend proxy."""
        if len(ohlcv) < 15:
            return False
        recent_obv = self._obv_proxy(ohlcv[-10:])
        earlier_obv = self._obv_proxy(ohlcv[-15:-5])
        return recent_obv > earlier_obv

    def _supertrend_proxy(self, ohlcv: List, period: int = 10, multiplier: float = 3.0) -> bool:
        """Educational Supertrend-like direction proxy (bullish if True)."""
        if len(ohlcv) < period + 1:
            return True
        atr = self._atr_proxy(ohlcv, period)
        hl2 = (ohlcv[-1][2] + ohlcv[-1][3]) / 2
        upper = hl2 + multiplier * atr
        lower = hl2 - multiplier * atr
        close = ohlcv[-1][4]
        # Simplified: bullish if close above lower band roughly
        return close > lower

    def _adx_proxy(self, ohlcv: List, period: int = 14) -> float:
        if len(ohlcv) < period + 1:
            return 20.0
        plus_dm, minus_dm, trs = [], [], []
        for i in range(1, min(period+1, len(ohlcv))):
            high, low, prev_high, prev_low, prev_close = ohlcv[-i][2], ohlcv[-i][3], ohlcv[-i-1][2], ohlcv[-i-1][3], ohlcv[-i-1][4]
            up_move = high - prev_high
            down_move = prev_low - low
            plus_dm.append(up_move if up_move > down_move and up_move > 0 else 0)
            minus_dm.append(down_move if down_move > up_move and down_move > 0 else 0)
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
            trs.append(tr)
        atr = np.mean(trs) or 1e-8
        plus_di = 100 * np.mean(plus_dm) / atr
        minus_di = 100 * np.mean(minus_dm) / atr
        dx = abs(plus_di - minus_di) / (plus_di + minus_di + 1e-8) * 100
        return min(60.0, dx)

    def _atr_proxy(self, ohlcv: List, period: int = 14) -> float:
        if len(ohlcv) < period + 1:
            return 0.0
        trs = []
        for i in range(1, min(period+1, len(ohlcv))):
            high, low, prev_close = ohlcv[-i][2], ohlcv[-i][3], ohlcv[-i-1][4]
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
            trs.append(tr)
        return np.mean(trs) if trs else 0.0

    def generate(self, market_data: Dict[str, Any], asset_class: str = "spot") -> Dict[str, Any]:
        ohlcv = market_data.get("ohlcv", [])
        if len(ohlcv) < 60:
            return {
                "action": "hold",
                "confidence": 0.0,
                "size_suggestion": 0.0,
                "reason": "Insufficient data",
                "asset_class": asset_class,
                "regime": "unknown"
            }

        closes = [c[4] for c in ohlcv]
        volumes = [c[5] for c in ohlcv]
        rsi = self._rsi(closes, self.rsi_period)
        stoch_rsi = self._stoch_rsi(closes, self.stoch_period)
        ema_fast = self._ema(closes, self.ema_fast)
        ema_slow = self._ema(closes, self.ema_slow)
        ema_long = self._ema(closes, min(self.ema_long, len(closes)))
        ema_vlong = self._ema(closes, min(self.ema_very_long, len(closes)))
        last_close = closes[-1]
        avg_vol = np.mean(volumes[-25:]) if len(volumes) >= 25 else np.mean(volumes)
        atr = self._atr_proxy(ohlcv)
        atr_pct = atr / last_close if last_close else 0
        macd = self._macd(closes)
        bb = self._bollinger(closes, self.bb_period)
        adx = self._adx_proxy(ohlcv)
        vwap = self._vwap_proxy(ohlcv)
        cmf = self._cmf_proxy(ohlcv, self.cmf_period)
        obv = self._obv_proxy(ohlcv)
        obv_trend_up = self._obv_trend(ohlcv)
        supertrend_bull = self._supertrend_proxy(ohlcv)
        above_vwap = last_close > vwap
        positive_flow = cmf > 0.04
        positive_obv = obv > 0 and obv_trend_up

        # Enhanced multi-horizon alignment with adaptive scoring
        short_up = ema_fast > ema_slow and last_close > ema_fast
        mid_up = ema_slow > ema_long and last_close > ema_slow
        long_up = ema_long > ema_vlong and last_close > ema_long
        horizon_score = (int(short_up) + int(mid_up) + int(long_up)) / 3.0
        trending_up = short_up and mid_up and adx > 21 and positive_flow and positive_obv and supertrend_bull
        ranging = abs(ema_fast - ema_slow) / last_close < 0.0065 and adx < 17
        regime = "trending" if trending_up else ("ranging" if ranging else "mixed")

        # Adaptive thresholds based on regime
        rsi_buy_thresh = 30 if regime == "ranging" else 35
        rsi_sell_thresh = 70 if regime == "ranging" else 65

        trend_up = short_up and macd["hist"] > 0 and stoch_rsi > 38 and positive_flow and positive_obv and supertrend_bull
        trend_down = ema_fast < ema_slow and last_close < ema_fast and macd["hist"] < 0 and stoch_rsi < 62 and cmf < -0.04 and not supertrend_bull
        oversold = rsi < rsi_buy_thresh and stoch_rsi < 22 and last_close < bb["lower"]
        overbought = rsi > rsi_sell_thresh and stoch_rsi > 78 and last_close > bb["upper"]
        volume_confirm = volumes[-1] > avg_vol * 1.12
        low_vol = atr_pct < 0.020
        high_vol = atr_pct > 0.052

        # Asset-class specific adjustments (enhanced v243)
        size_mult = 1.0
        conf_boost = 1.0
        extra_filters = True
        if asset_class == "futures":
            size_mult = 0.18
            conf_boost = 0.72
            extra_filters = adx > 25 and low_vol and positive_flow and positive_obv and supertrend_bull
        elif asset_class == "defi":
            size_mult = 0.11
            conf_boost = 0.68
            extra_filters = low_vol
        elif asset_class == "options":
            size_mult = 0.07
            conf_boost = 0.62
            extra_filters = high_vol or ranging
        elif asset_class == "stable":
            size_mult = 0.30
            conf_boost = 0.82
            extra_filters = True

        confluence = horizon_score * (1.15 if above_vwap and positive_flow and positive_obv and supertrend_bull else 0.80)

        if trend_up and volume_confirm and not overbought and regime == "trending" and low_vol and not high_vol and macd["macd"] > 0 and extra_filters and above_vwap:
            conf = 0.89 * confluence * conf_boost
            return {
                "action": "buy",
                "confidence": min(0.97, conf),
                "size_suggestion": 0.0085 * size_mult,
                "reason": f"Multi-horizon multi-factor trend up (regime={regime}, ADX~{adx:.0f}, StochRSI={stoch_rsi:.0f}, MACD+, VWAP+, CMF={cmf:.2f}, OBV+, Supertrend+, horizon={horizon_score:.2f}), RSI={rsi:.1f}, ATR%={atr_pct:.3f}",
                "asset_class": asset_class,
                "regime": regime
            }
        elif trend_down and volume_confirm and not oversold and extra_filters:
            conf = 0.81 * confluence * conf_boost
            return {
                "action": "sell",
                "confidence": min(0.93, conf),
                "size_suggestion": 0.006 * size_mult,
                "reason": f"Trend down with MACD-/StochRSI/CMF-, Supertrend-, RSI={rsi:.1f}, regime={regime}, ADX~{adx:.0f}, CMF={cmf:.2f}, OBV proxy",
                "asset_class": asset_class,
                "regime": regime
            }
        elif oversold and ranging and not trend_down and low_vol and extra_filters:
            return {
                "action": "buy",
                "confidence": 0.56 * conf_boost,
                "size_suggestion": 0.0038 * size_mult,
                "reason": f"Mean reversion in ranging: RSI/StochRSI oversold ({rsi:.1f}/{stoch_rsi:.0f}), below BB, ADX~{adx:.0f}, CMF={cmf:.2f}, adaptive thresh",
                "asset_class": asset_class,
                "regime": regime
            }
        elif overbought and ranging and not trend_up and extra_filters:
            return {
                "action": "sell",
                "confidence": 0.56 * conf_boost,
                "size_suggestion": 0.0038 * size_mult,
                "reason": f"Mean reversion: RSI/StochRSI overbought above BB in ranging, ADX~{adx:.0f}, adaptive",
                "asset_class": asset_class,
                "regime": regime
            }

        return {
            "action": "hold",
            "confidence": 0.17,
            "size_suggestion": 0.0,
            "reason": f"No clear multi-factor signal (RSI={rsi:.1f}, StochRSI={stoch_rsi:.0f}, regime={regime}, ADX~{adx:.0f}, above_VWAP={above_vwap}, CMF={cmf:.2f}, OBV+, Supertrend={supertrend_bull}, horizon={horizon_score:.2f})",
            "asset_class": asset_class,
            "regime": regime
        }
