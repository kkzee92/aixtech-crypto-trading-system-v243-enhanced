# Automated Cryptocurrency Trading Information System (Enhanced v243)

**Educational & Architectural Framework** — Not financial advice. Use at your own risk. No live trading execution. Paper/simulation only.

This enhanced repository (building on v242 and inspired by zeekiankok92 agent-harness patterns) provides a modular, secure architecture for automated cryptocurrency trading information systems. Focus areas:

- Multi-source data ingestion with validation, multi-horizon analysis, and adaptive indicators (EMA, RSI, StochRSI, MACD, Bollinger, ADX-proxy, VWAP proxy, CMF proxy, OBV proxy with trend, Supertrend proxy)
- Asset-class specific adaptive strategies (Spot, Perpetual Futures, Options, DeFi/Yield, Stablecoins) with improved regime detection, multi-horizon confluence scoring, volume-flow filters, adaptive thresholds, Supertrend confirmation, and asset-class tuned rules
- Mandatory RiskGate with multi-level kill switches, tighter position limits, anomaly-aware gating, HMAC audit, and expanded disclosure trails
- Cybersecurity & data security architecture (zero-trust, auditability, advanced anomaly detection, encryption stubs, AI-agent harness inspired disclosure trails, safety gates, and PDPA-like guards)
- Inspired by AI coding-agent harness patterns (CI gates, disclosure trails, safety invariants) for safe, auditable decision flows

## Architecture Overview

See full details in the repository. Educational/paper only.

**Disclaimer**: Educational project only. Crypto trading involves substantial risk of loss. This system contains no live order execution.

## License
MIT
