"""数据抓取模块"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import akshare as ak
import feedparser
import requests
from loguru import logger


@dataclass
class NewsItem:
    title: str
    content: str
    source: str
    url: str = ""
    publish_time: str = ""
    category: str = "财经"


@dataclass
class StockQuote:
    code: str
    name: str
    price: float
    change_pct: float
    volume: float
    amount: float
    high: float
    low: float
    open: float
    prev_close: float
    pe: Optional[float] = None
    pb: Optional[float] = None
    market_cap: Optional[float] = None


class NewsFetcher:
    """财经新闻抓取器"""

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    def fetch_eastmoney(self, limit: int = 10) -> list[NewsItem]:
        """抓取东方财富财经新闻"""
        return self._fetch_eastmoney_fallback(limit)

    def _fetch_eastmoney_fallback(self, limit: int) -> list[NewsItem]:
        """东方财富备用抓取"""
        news_list = []
        try:
            url = (
                "https://np-listapi.eastmoney.com/comm/web/getNewsByColumns"
                "?client=web&biz=web_news_col&column=350&pageSize=20"
            )
            resp = requests.get(url, headers=self.HEADERS, timeout=10)
            resp.raise_for_status()
            payload = resp.json()
            items = (payload.get("data") or {}).get("list") or []
            for item in items[:limit]:
                if not isinstance(item, dict):
                    continue
                news_list.append(
                    NewsItem(
                        title=str(item.get("title", "")),
                        content=str(item.get("summary", ""))[:500],
                        source="东方财富",
                        url=str(item.get("url", item.get("art_url", ""))),
                        publish_time=str(item.get("showTime", "")),
                    )
                )
        except Exception as e:
            logger.warning(f"东方财富备用抓取失败: {e}")
        return news_list

    def fetch_cls(self, limit: int = 10) -> list[NewsItem]:
        """抓取财联社电报"""
        news_list = []
        try:
            df = ak.stock_info_global_cls()
            if df is not None and not df.empty:
                for _, row in df.head(limit).iterrows():
                    news_list.append(
                        NewsItem(
                            title=str(row.get("标题", row.get("content", "")))[:100],
                            content=str(row.get("内容", row.get("content", ""))),
                            source="财联社",
                            publish_time=str(row.get("发布日期", row.get("datetime", ""))),
                        )
                    )
        except Exception as e:
            logger.warning(f"财联社抓取失败: {e}")
        return news_list

    def fetch_rss(self, url: str, source_name: str, limit: int = 10) -> list[NewsItem]:
        """抓取 RSS 国际财经新闻"""
        news_list = []
        try:
            resp = requests.get(url, headers=self.HEADERS, timeout=10)
            feed = feedparser.parse(resp.content)
            for entry in feed.entries[:limit]:
                news_list.append(
                    NewsItem(
                        title=entry.get("title", ""),
                        content=entry.get("summary", "")[:500],
                        source=source_name,
                        url=entry.get("link", ""),
                        publish_time=entry.get("published", ""),
                        category="国际财经",
                    )
                )
        except Exception as e:
            logger.warning(f"RSS {source_name} 抓取失败: {e}")
        return news_list

    def fetch_all(self, sources_config: list[dict], max_per_source: int = 10) -> list[NewsItem]:
        """根据配置抓取所有新闻源"""
        all_news = []
        for src in sources_config:
            if not src.get("enabled", True):
                continue
            src_type = src.get("type", "")
            name = src.get("name", src_type)

            if src_type == "eastmoney":
                all_news.extend(self.fetch_eastmoney(max_per_source))
            elif src_type == "cls":
                all_news.extend(self.fetch_cls(max_per_source))
            elif src_type == "rss":
                url = src.get("url", "")
                if url:
                    all_news.extend(self.fetch_rss(url, name, max_per_source))

        logger.info(f"共抓取 {len(all_news)} 条新闻")
        return all_news


class StockDataFetcher:
    """股票数据抓取器"""

    def get_realtime_quote(self, code: str) -> Optional[StockQuote]:
        """获取实时行情"""
        try:
            df = ak.stock_bid_ask_em(symbol=code)
            if df is None or df.empty:
                return self._get_realtime_quote_fallback(code)

            data = {str(row.iloc[0]): row.iloc[1] for _, row in df.iterrows()}
            price = self._safe_float(data.get("最新", data.get("最新价")))
            if price is None:
                return self._get_realtime_quote_fallback(code)

            return StockQuote(
                code=code,
                name=str(data.get("名称", code)),
                price=price,
                change_pct=self._safe_float(data.get("涨幅", data.get("涨跌幅"))) or 0.0,
                volume=self._safe_float(data.get("总手", data.get("成交量"))) or 0.0,
                amount=self._safe_float(data.get("金额", data.get("成交额"))) or 0.0,
                high=self._safe_float(data.get("最高")) or price,
                low=self._safe_float(data.get("最低")) or price,
                open=self._safe_float(data.get("今开", data.get("开盘"))) or price,
                prev_close=self._safe_float(data.get("昨收")) or price,
            )
        except Exception as e:
            logger.error(f"获取 {code} 实时行情失败: {e}")
            return self._get_realtime_quote_fallback(code)

    def _get_realtime_quote_fallback(self, code: str) -> Optional[StockQuote]:
        """从日K线获取最新行情"""
        try:
            df = ak.stock_zh_a_hist(symbol=code, period="daily", adjust="qfq")
            if df is None or df.empty:
                return None
            latest = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else latest
            close = float(latest["收盘"])
            prev_close = float(prev["收盘"])
            change_pct = (close - prev_close) / prev_close * 100 if prev_close else 0

            info = ak.stock_individual_info_em(symbol=code)
            name = code
            if info is not None and not info.empty:
                for _, row in info.iterrows():
                    key = str(row.iloc[0])
                    if key in ("股票简称", "简称"):
                        name = str(row.iloc[1])
                        break

            return StockQuote(
                code=code,
                name=name,
                price=close,
                change_pct=change_pct,
                volume=float(latest.get("成交量", 0)),
                amount=float(latest.get("成交额", 0)),
                high=float(latest["最高"]),
                low=float(latest["最低"]),
                open=float(latest["开盘"]),
                prev_close=prev_close,
            )
        except Exception as e:
            logger.error(f"备用行情获取 {code} 失败: {e}")
            return None

    @staticmethod
    def _safe_float(val) -> Optional[float]:
        if val is None:
            return None
        try:
            s = str(val).replace("%", "").replace(",", "").strip()
            if s in ("", "-", "--", "nan"):
                return None
            return float(s)
        except (ValueError, TypeError):
            return None

    def get_history(self, code: str, days: int = 120):
        """获取历史K线数据"""
        import pandas as pd

        try:
            df = ak.stock_zh_a_hist(
                symbol=code,
                period="daily",
                adjust="qfq",
            )
            if df is not None and not df.empty:
                return df.tail(days)
        except Exception as e:
            logger.error(f"获取 {code} 历史数据失败: {e}")
        return pd.DataFrame()

    def get_fundamental(self, code: str) -> dict:
        """获取基本面数据"""
        result = {}
        try:
            info = ak.stock_individual_info_em(symbol=code)
            if info is not None and not info.empty:
                for _, row in info.iterrows():
                    key = str(row.iloc[0])
                    val = row.iloc[1]
                    result[key] = val
        except Exception as e:
            logger.warning(f"获取 {code} 基本面失败: {e}")

        try:
            df = ak.stock_financial_analysis_indicator(symbol=code, start_year="2024")
            if df is not None and not df.empty:
                latest = df.iloc[-1]
                result["ROE"] = latest.get("净资产收益率(%)", latest.get("净资产收益率", None))
                result["毛利率"] = latest.get("销售毛利率(%)", None)
                result["净利率"] = latest.get("销售净利率(%)", None)
                result["资产负债率"] = latest.get("资产负债率(%)", None)
        except Exception as e:
            logger.debug(f"获取 {code} 财务指标失败: {e}")

        return result

    def get_market_index(self) -> dict:
        """获取主要指数"""
        indices = {}
        index_map = {
            "sh000001": "上证指数",
            "sz399001": "深证成指",
            "sz399006": "创业板指",
            "sh000300": "沪深300",
        }
        for symbol, name in index_map.items():
            try:
                df = ak.stock_zh_index_daily_em(symbol=symbol)
                if df is not None and not df.empty:
                    latest = df.iloc[-1]
                    prev = df.iloc[-2] if len(df) > 1 else latest
                    close = float(latest["close"])
                    prev_close = float(prev["close"])
                    indices[name] = {
                        "price": close,
                        "change_pct": (close - prev_close) / prev_close * 100 if prev_close else 0,
                    }
            except Exception:
                continue

        if not indices:
            try:
                df = ak.stock_zh_index_spot_em()
                fallback = {"000001": "上证指数", "399001": "深证成指", "399006": "创业板指", "000300": "沪深300"}
                for code, name in fallback.items():
                    row = df[df["代码"] == code]
                    if not row.empty:
                        r = row.iloc[0]
                        indices[name] = {"price": float(r["最新价"]), "change_pct": float(r["涨跌幅"])}
            except Exception as e:
                logger.error(f"获取指数失败: {e}")
        return indices

    def get_north_flow(self) -> dict:
        """获取北向资金流向"""
        try:
            df = ak.stock_hsgt_north_net_flow_in_em(symbol="北上")
            if df is not None and not df.empty:
                latest = df.iloc[-1]
                return {
                    "date": str(latest.get("日期", "")),
                    "net_flow": float(latest.get("当日净流入", latest.get("value", 0))),
                }
        except Exception as e:
            logger.warning(f"获取北向资金失败: {e}")
        return {}

    def get_stock_news(self, code: str, limit: int = 5) -> list[NewsItem]:
        """获取个股相关新闻"""
        news_list = []
        try:
            df = ak.stock_news_em(symbol=code)
            if df is not None and not df.empty:
                for _, row in df.head(limit).iterrows():
                    news_list.append(
                        NewsItem(
                            title=str(row.get("新闻标题", "")),
                            content=str(row.get("新闻内容", ""))[:300],
                            source="东方财富",
                            url=str(row.get("新闻链接", "")),
                            publish_time=str(row.get("发布时间", "")),
                        )
                    )
        except Exception as e:
            logger.warning(f"获取 {code} 个股新闻失败: {e}")
        return news_list
