"""分析引擎 - 编排所有模块"""

from datetime import datetime

from loguru import logger

from src.analysis.fundamental import FundamentalAnalyzer
from src.analysis.trading import TradeAnalyzer
from src.config import config
from src.data.fetcher import NewsFetcher, StockDataFetcher
from src.llm.analyzer import LLMAnalyzer
from src.notification.wechat import WeChatPusher
from src.visualization.charts import ChartGenerator


class AnalysisEngine:
    """核心分析引擎"""

    def __init__(self):
        self.news_fetcher = NewsFetcher()
        self.stock_fetcher = StockDataFetcher()
        self.fund_analyzer = FundamentalAnalyzer(config.analysis_config)
        self.trade_analyzer = TradeAnalyzer(config.analysis_config)
        self.llm = LLMAnalyzer()
        self.pusher = WeChatPusher()
        self.charts = ChartGenerator()

    def run_full_analysis(self, watchlist: list[str] | None = None) -> dict:
        watchlist = watchlist or config.watchlist
        logger.info(f"开始分析，自选股: {watchlist}")

        news_cfg = config.news_config
        news_items = self.news_fetcher.fetch_all(
            news_cfg.get("sources", []),
            news_cfg.get("max_items_per_source", 10),
        )

        indices = self.stock_fetcher.get_market_index()
        north_flow = self.stock_fetcher.get_north_flow()

        stock_results = []
        stock_reports_for_llm = []
        trade_signals = []

        for code in watchlist:
            logger.info(f"分析 {code}...")
            sr = self._analyze_single_stock(code)
            if sr:
                stock_results.append(sr)
                stock_reports_for_llm.append({
                    "code": code,
                    "name": sr["name"],
                    "quote_info": self._format_quote(sr.get("quote")),
                    "fundamental": sr.get("fundamental_report").summary if sr.get("fundamental_report") else "",
                    "trade": sr.get("trade_signal").summary if sr.get("trade_signal") else "",
                    "news": "\n".join(f"- {n.title}" for n in sr.get("stock_news", [])),
                })
                if sr.get("trade_signal"):
                    trade_signals.append(sr["trade_signal"])

        overview_chart = self.charts.generate_market_overview(indices, trade_signals)

        llm_result = self.llm.generate_daily_report(
            indices, north_flow, news_items, stock_reports_for_llm
        )

        for i, sr in enumerate(stock_results):
            if i < len(stock_reports_for_llm) and self.llm.is_available:
                ai_parts = llm_result.stock_analysis.split("### ")
                for part in ai_parts:
                    if sr["code"] in part:
                        sr["ai_analysis"] = part.strip()
                        break

        report = llm_result.full_report

        report_path = config.output_dir / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        logger.info(f"报告已保存: {report_path}")

        return {
            "indices": indices,
            "north_flow": north_flow,
            "news": news_items,
            "stocks": stock_results,
            "report": report,
            "report_path": str(report_path),
            "overview_chart": overview_chart,
            "timestamp": datetime.now().isoformat(),
        }

    def _analyze_single_stock(self, code: str) -> dict | None:
        quote = self.stock_fetcher.get_realtime_quote(code)
        if not quote:
            return None

        history = self.stock_fetcher.get_history(code)
        fundamental_data = self.stock_fetcher.get_fundamental(code)
        stock_news = self.stock_fetcher.get_stock_news(code)

        fund_report = self.fund_analyzer.analyze(code, quote.name, fundamental_data)
        trade_signal = self.trade_analyzer.analyze(code, quote.name, history, quote.price)

        chart_path = self.charts.generate_kline_chart(code, quote.name, history, trade_signal)
        self.charts.generate_score_radar(code, quote.name, fund_report.score, trade_signal.score)

        return {
            "code": code,
            "name": quote.name,
            "quote": quote,
            "fundamental_report": fund_report,
            "trade_signal": trade_signal,
            "stock_news": stock_news,
            "chart_path": chart_path,
        }

    def _format_quote(self, quote) -> str:
        if not quote:
            return "暂无数据"
        return (
            f"现价: {quote.price:.2f} ({quote.change_pct:+.2f}%)\n"
            f"开: {quote.open:.2f} 高: {quote.high:.2f} 低: {quote.low:.2f}\n"
            f"成交额: {quote.amount/1e8:.2f}亿"
        )

    def run_and_push(self, watchlist: list[str] | None = None) -> dict:
        results = self.run_full_analysis(watchlist)
        report = results.get("report", "")
        if report:
            self.pusher.push_daily_report(report)
        return results
