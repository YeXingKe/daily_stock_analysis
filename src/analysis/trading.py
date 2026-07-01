"""买卖信号分析模块 - 技术面"""

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd
from loguru import logger


def _calc_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, float("nan"))
    return 100 - (100 / (1 + rs))


def _calc_macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def _calc_bollinger(close: pd.Series, window: int = 20, num_std: float = 2):
    mid = close.rolling(window).mean()
    std = close.rolling(window).std()
    return mid + num_std * std, mid - num_std * std


@dataclass
class TradeSignal:
    code: str
    name: str
    action: str = "观望"  # 买入 / 卖出 / 观望 / 加仓 / 减仓
    confidence: float = 0.0
    score: float = 50.0
    signals: list[str] = field(default_factory=list)
    support: Optional[float] = None
    resistance: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    summary: str = ""


class TradeAnalyzer:
    """买卖信号分析器 - 操盘手视角"""

    def __init__(self, config: dict | None = None):
        cfg = config or {}
        tech = cfg.get("technical", {})
        self.ma_short = tech.get("ma_short", 5)
        self.ma_mid = tech.get("ma_mid", 20)
        self.ma_long = tech.get("ma_long", 60)
        self.rsi_period = tech.get("rsi_period", 14)
        self.rsi_oversold = tech.get("rsi_oversold", 30)
        self.rsi_overbought = tech.get("rsi_overbought", 70)

    def analyze(self, code: str, name: str, df: pd.DataFrame, current_price: float) -> TradeSignal:
        signal = TradeSignal(code=code, name=name)

        if df is None or df.empty or len(df) < self.ma_long:
            signal.action = "观望"
            signal.summary = f"【{name}】数据不足，无法分析"
            return signal

        df = df.copy()
        col_map = {"日期": "date", "开盘": "open", "收盘": "close", "最高": "high", "最低": "low", "成交量": "volume"}
        df.rename(columns={k: v for k, v in col_map.items() if k in df.columns}, inplace=True)

        close = df["close"].astype(float)
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        volume = df["volume"].astype(float)

        ma5 = close.rolling(self.ma_short).mean()
        ma20 = close.rolling(self.ma_mid).mean()
        ma60 = close.rolling(self.ma_long).mean()

        rsi = _calc_rsi(close, self.rsi_period)
        macd_line, macd_signal_line, macd_hist = _calc_macd(close)
        bb_upper, bb_lower = _calc_bollinger(close)

        vol_ma20 = volume.rolling(20).mean()

        score = 50.0
        signals = []
        buy_count = 0
        sell_count = 0

        latest_close = close.iloc[-1]
        latest_ma5 = ma5.iloc[-1]
        latest_ma20 = ma20.iloc[-1]
        latest_ma60 = ma60.iloc[-1]
        latest_rsi = rsi.iloc[-1]
        latest_macd = macd_line.iloc[-1]
        latest_macd_sig = macd_signal_line.iloc[-1]
        latest_macd_hist = macd_hist.iloc[-1]
        prev_macd_hist = macd_hist.iloc[-2] if len(macd_hist) > 1 else 0

        # 均线多头排列
        if latest_ma5 > latest_ma20 > latest_ma60:
            signals.append("均线多头排列，趋势向上")
            buy_count += 2
            score += 15
        elif latest_ma5 < latest_ma20 < latest_ma60:
            signals.append("均线空头排列，趋势向下")
            sell_count += 2
            score -= 15

        # 金叉/死叉
        if ma5.iloc[-2] <= ma20.iloc[-2] and latest_ma5 > latest_ma20:
            signals.append("MA5上穿MA20金叉，买入信号")
            buy_count += 2
            score += 12
        elif ma5.iloc[-2] >= ma20.iloc[-2] and latest_ma5 < latest_ma20:
            signals.append("MA5下穿MA20死叉，卖出信号")
            sell_count += 2
            score -= 12

        # RSI
        if latest_rsi < self.rsi_oversold:
            signals.append(f"RSI={latest_rsi:.1f}超卖，可能反弹")
            buy_count += 1
            score += 8
        elif latest_rsi > self.rsi_overbought:
            signals.append(f"RSI={latest_rsi:.1f}超买，注意回调")
            sell_count += 1
            score -= 8

        # MACD
        if prev_macd_hist <= 0 and latest_macd_hist > 0:
            signals.append("MACD柱状线由负转正，动能增强")
            buy_count += 1
            score += 10
        elif prev_macd_hist >= 0 and latest_macd_hist < 0:
            signals.append("MACD柱状线由正转负，动能减弱")
            sell_count += 1
            score -= 10

        if latest_macd > latest_macd_sig:
            signals.append("MACD在零轴上方且DIF>DEA")
            buy_count += 1
            score += 5
        elif latest_macd < latest_macd_sig:
            sell_count += 1
            score -= 5

        # 布林带
        if latest_close <= bb_lower.iloc[-1]:
            signals.append("价格触及布林下轨，超卖")
            buy_count += 1
            score += 6
        elif latest_close >= bb_upper.iloc[-1]:
            signals.append("价格触及布林上轨，超买")
            sell_count += 1
            score -= 6

        # 量价关系
        if volume.iloc[-1] > vol_ma20.iloc[-1] * 1.5:
            if close.iloc[-1] > close.iloc[-2]:
                signals.append("放量上涨，资金介入")
                buy_count += 1
                score += 8
            else:
                signals.append("放量下跌，注意出货")
                sell_count += 1
                score -= 8

        # 支撑阻力
        recent_low = low.tail(20).min()
        recent_high = high.tail(20).max()
        signal.support = round(float(recent_low), 2)
        signal.resistance = round(float(recent_high), 2)
        signal.stop_loss = round(float(recent_low * 0.97), 2)
        signal.take_profit = round(float(recent_high * 1.03), 2)

        score = max(0, min(100, score))
        signal.score = score
        signal.signals = signals

        # 综合判断
        if buy_count >= 3 and sell_count <= 1:
            signal.action = "买入"
            signal.confidence = min(0.9, 0.5 + buy_count * 0.1)
        elif sell_count >= 3 and buy_count <= 1:
            signal.action = "卖出"
            signal.confidence = min(0.9, 0.5 + sell_count * 0.1)
        elif buy_count > sell_count:
            signal.action = "加仓"
            signal.confidence = 0.5 + (buy_count - sell_count) * 0.08
        elif sell_count > buy_count:
            signal.action = "减仓"
            signal.confidence = 0.5 + (sell_count - buy_count) * 0.08
        else:
            signal.action = "观望"
            signal.confidence = 0.3

        signal.summary = self._generate_summary(signal, current_price)
        return signal

    def _generate_summary(self, signal: TradeSignal, price: float) -> str:
        parts = [
            f"【{signal.name}({signal.code})】操作建议: {signal.action} "
            f"(置信度{signal.confidence*100:.0f}%, 技术评分{signal.score:.0f})"
        ]
        parts.append(f"现价: {price:.2f} | 支撑: {signal.support} | 阻力: {signal.resistance}")
        parts.append(f"止损参考: {signal.stop_loss} | 止盈参考: {signal.take_profit}")
        if signal.signals:
            parts.append("信号: " + "; ".join(signal.signals[:4]))
        return "\n".join(parts)
