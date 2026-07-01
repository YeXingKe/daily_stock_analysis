"""LLM 智能分析模块 - 调用 OpenAI 兼容 API"""

from dataclasses import dataclass
from typing import Optional

from loguru import logger
from openai import OpenAI

from src.config import config


@dataclass
class LLMAnalysis:
    market_overview: str = ""
    stock_analysis: str = ""
    trading_advice: str = ""
    risk_warning: str = ""
    full_report: str = ""


class LLMAnalyzer:
    """基于大模型的深度分析"""

    SYSTEM_PROMPT = """你是一位拥有20年实战经验的资深A股操盘手，擅长：
- 宏观政策与行业趋势研判
- 基本面深度分析与估值定价
- 技术面买卖点精准把握
- 风险控制和仓位管理

分析要求：
1. 语言简洁专业，直击要点，像给交易员的内参报告
2. 给出明确的操作建议（买入/卖出/观望/加仓/减仓）和仓位建议
3. 必须指出核心风险和关键催化剂
4. 结合国内外财经新闻进行关联分析
5. 使用中文输出，格式清晰，使用 Markdown"""

    def __init__(self):
        self.client = None
        llm_cfg = config.llm_config
        self.role = llm_cfg.get("role", "资深A股操盘手")
        self.max_tokens = llm_cfg.get("max_tokens", 4096)
        self.temperature = llm_cfg.get("temperature", 0.3)

        if config.llm_api_key and config.llm_api_key != "your_api_key_here":
            self.client = OpenAI(
                api_key=config.llm_api_key,
                base_url=config.llm_base_url,
            )
            self.model = config.llm_model
        else:
            logger.warning("LLM API Key 未配置，将跳过 AI 深度分析")

    @property
    def is_available(self) -> bool:
        return self.client is not None

    def _call_llm(self, user_prompt: str) -> str:
        if not self.client:
            return ""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            return f"AI 分析暂不可用: {e}"

    def analyze_market(
        self,
        indices: dict,
        north_flow: dict,
        news_summary: str,
    ) -> str:
        prompt = f"""请对今日A股市场进行开盘前/收盘后分析：

## 主要指数
{self._format_indices(indices)}

## 北向资金
{self._format_north_flow(north_flow)}

## 今日重要财经新闻
{news_summary}

请给出：
1. 大盘研判（趋势、关键点位）
2. 板块热点与轮动方向
3. 今日操作策略（仓位建议）
4. 需要关注的风险事件"""
        return self._call_llm(prompt)

    def analyze_stock(
        self,
        code: str,
        name: str,
        quote_info: str,
        fundamental_summary: str,
        trade_summary: str,
        stock_news: str,
    ) -> str:
        prompt = f"""请对以下自选股进行深度分析：

## 股票: {name}({code})

### 行情数据
{quote_info}

### 基本面分析
{fundamental_summary}

### 技术面信号
{trade_summary}

### 相关新闻
{stock_news}

请给出：
1. 综合评级（强烈买入/买入/持有/减仓/卖出）
2. 核心投资逻辑（3条以内）
3. 具体操作建议（入场价、止损位、目标价）
4. 主要风险点
5. 建议仓位比例"""
        return self._call_llm(prompt)

    def generate_daily_report(
        self,
        indices: dict,
        north_flow: dict,
        news_items: list,
        stock_reports: list[dict],
    ) -> LLMAnalysis:
        result = LLMAnalysis()

        news_summary = "\n".join(
            f"- [{n.source}] {n.title}" for n in news_items[:15]
        )

        if not self.is_available:
            result.full_report = self._generate_offline_report(
                indices, north_flow, news_items, stock_reports
            )
            return result

        result.market_overview = self.analyze_market(indices, north_flow, news_summary)

        stock_analyses = []
        for sr in stock_reports:
            analysis = self.analyze_stock(
                code=sr["code"],
                name=sr["name"],
                quote_info=sr.get("quote_info", ""),
                fundamental_summary=sr.get("fundamental", ""),
                trade_summary=sr.get("trade", ""),
                stock_news=sr.get("news", ""),
            )
            stock_analyses.append(f"### {sr['name']}({sr['code']})\n{analysis}")

        result.stock_analysis = "\n\n".join(stock_analyses)
        result.full_report = self._compose_full_report(
            result.market_overview, result.stock_analysis, indices, news_items
        )
        return result

    def _format_indices(self, indices: dict) -> str:
        if not indices:
            return "暂无数据"
        lines = []
        for name, data in indices.items():
            lines.append(f"- {name}: {data['price']:.2f} ({data['change_pct']:+.2f}%)")
        return "\n".join(lines)

    def _format_north_flow(self, north_flow: dict) -> str:
        if not north_flow:
            return "暂无数据"
        flow = north_flow.get("net_flow", 0)
        direction = "净流入" if flow > 0 else "净流出"
        return f"日期: {north_flow.get('date', '')}, {direction}: {abs(flow):.2f}亿"

    def _compose_full_report(
        self, market: str, stocks: str, indices: dict, news_items: list
    ) -> str:
        from datetime import datetime

        date_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        header = f"# 📊 每日股票分析报告\n> 生成时间: {date_str}\n\n"

        index_section = "## 📈 市场概况\n"
        for name, data in indices.items():
            emoji = "🔴" if data["change_pct"] < 0 else "🟢"
            index_section += f"{emoji} **{name}**: {data['price']:.2f} ({data['change_pct']:+.2f}%)\n"

        news_section = "## 📰 重要资讯\n"
        for n in news_items[:8]:
            news_section += f"- [{n.source}] {n.title}\n"

        return header + index_section + "\n" + news_section + "\n## 🧠 AI 市场研判\n" + market + "\n\n## 📋 个股深度分析\n" + stocks

    def _generate_offline_report(
        self, indices: dict, north_flow: dict, news_items: list, stock_reports: list[dict]
    ) -> str:
        from datetime import datetime

        date_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        lines = [f"# 📊 每日股票分析报告 (离线模式)", f"> 生成时间: {date_str}\n"]

        lines.append("## 📈 市场概况")
        for name, data in indices.items():
            emoji = "🔴" if data["change_pct"] < 0 else "🟢"
            lines.append(f"{emoji} **{name}**: {data['price']:.2f} ({data['change_pct']:+.2f}%)")

        if north_flow:
            flow = north_flow.get("net_flow", 0)
            direction = "净流入" if flow > 0 else "净流出"
            lines.append(f"\n💰 北向资金{direction}: {abs(flow):.2f}亿")

        lines.append("\n## 📰 重要资讯")
        for n in news_items[:8]:
            lines.append(f"- [{n.source}] {n.title}")

        lines.append("\n## 📋 个股分析")
        for sr in stock_reports:
            lines.append(f"\n### {sr['name']}({sr['code']})")
            lines.append(sr.get("fundamental", ""))
            lines.append(sr.get("trade", ""))

        lines.append("\n> 💡 配置 LLM_API_KEY 后可启用 AI 深度分析")
        return "\n".join(lines)
