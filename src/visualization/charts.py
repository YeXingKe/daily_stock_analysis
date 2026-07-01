"""可视化模块 - 图表生成与 Streamlit 仪表盘"""

from datetime import datetime
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from loguru import logger

from src.config import config

matplotlib.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
matplotlib.rcParams["axes.unicode_minus"] = False


class ChartGenerator:
    """K线和技术指标图表"""

    def __init__(self):
        self.output_dir = config.output_dir / "charts"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.chart_days = config.viz_config.get("chart_days", 120)

    def generate_kline_chart(
        self, code: str, name: str, df: pd.DataFrame, trade_signal=None
    ) -> str:
        if df is None or df.empty:
            return ""

        df = df.tail(self.chart_days).copy()
        col_map = {"日期": "date", "开盘": "open", "收盘": "close", "最高": "high", "最低": "low", "成交量": "volume"}
        df.rename(columns={k: v for k, v in col_map.items() if k in df.columns}, inplace=True)

        close = df["close"].astype(float)
        ma5 = close.rolling(5).mean()
        ma20 = close.rolling(20).mean()
        ma60 = close.rolling(60).mean()

        fig = make_subplots(
            rows=2, cols=1, shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.7, 0.3],
            subplot_titles=(f"{name}({code}) K线图", "成交量"),
        )

        # K线
        fig.add_trace(
            go.Candlestick(
                x=df["date"],
                open=df["open"], high=df["high"],
                low=df["low"], close=df["close"],
                name="K线",
            ),
            row=1, col=1,
        )

        fig.add_trace(go.Scatter(x=df["date"], y=ma5, name="MA5", line=dict(color="orange", width=1)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df["date"], y=ma20, name="MA20", line=dict(color="blue", width=1)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df["date"], y=ma60, name="MA60", line=dict(color="purple", width=1)), row=1, col=1)

        if trade_signal and trade_signal.support:
            fig.add_hline(y=trade_signal.support, line_dash="dash", line_color="green",
                          annotation_text=f"支撑 {trade_signal.support}", row=1, col=1)
        if trade_signal and trade_signal.resistance:
            fig.add_hline(y=trade_signal.resistance, line_dash="dash", line_color="red",
                          annotation_text=f"阻力 {trade_signal.resistance}", row=1, col=1)

        # 成交量
        colors = ["red" if c >= o else "green" for c, o in zip(df["close"], df["open"])]
        fig.add_trace(
            go.Bar(x=df["date"], y=df["volume"], name="成交量", marker_color=colors, opacity=0.6),
            row=2, col=1,
        )

        action = trade_signal.action if trade_signal else "分析中"
        fig.update_layout(
            title=f"{name}({code}) - 操作建议: {action}",
            xaxis_rangeslider_visible=False,
            height=700,
            template=config.viz_config.get("theme", "plotly_white"),
            showlegend=True,
        )

        filepath = self.output_dir / f"{code}_kline.html"
        fig.write_html(str(filepath))
        logger.info(f"K线图已保存: {filepath}")
        return str(filepath)

    def generate_market_overview(self, indices: dict, stock_signals: list) -> str:
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))

        # 指数涨跌幅
        if indices:
            names = list(indices.keys())
            changes = [indices[n]["change_pct"] for n in names]
            colors = ["#ef5350" if c < 0 else "#26a69a" for c in changes]
            axes[0].barh(names, changes, color=colors)
            axes[0].set_title("主要指数涨跌幅 (%)")
            axes[0].axvline(x=0, color="gray", linewidth=0.5)

        # 个股信号分布
        if stock_signals:
            actions = [s.action for s in stock_signals]
            action_counts = {}
            for a in actions:
                action_counts[a] = action_counts.get(a, 0) + 1
            color_map = {"买入": "#26a69a", "卖出": "#ef5350", "加仓": "#66bb6a",
                         "减仓": "#ffa726", "观望": "#78909c"}
            bar_colors = [color_map.get(a, "#78909c") for a in action_counts.keys()]
            axes[1].bar(action_counts.keys(), action_counts.values(), color=bar_colors)
            axes[1].set_title("自选股操作建议分布")

        plt.tight_layout()
        filepath = self.output_dir / "market_overview.png"
        plt.savefig(filepath, dpi=150, bbox_inches="tight")
        plt.close()
        return str(filepath)

    def generate_score_radar(self, code: str, name: str, fund_score: float, trade_score: float) -> str:
        categories = ["基本面", "技术面", "综合"]
        avg = (fund_score + trade_score) / 2
        values = [fund_score, trade_score, avg]

        fig = go.Figure(data=go.Scatterpolar(
            r=values + [values[0]],
            theta=categories + [categories[0]],
            fill="toself",
            name=name,
        ))
        fig.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
            title=f"{name}({code}) 综合评分",
            showlegend=False,
        )
        filepath = self.output_dir / f"{code}_radar.html"
        fig.write_html(str(filepath))
        return str(filepath)
