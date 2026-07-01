"""基本面分析模块"""

from dataclasses import dataclass, field
from typing import Optional

from loguru import logger


@dataclass
class FundamentalReport:
    code: str
    name: str
    score: float = 0.0
    rating: str = "中性"
    signals: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    summary: str = ""


class FundamentalAnalyzer:
    """基本面分析器 - 资深操盘手视角"""

    def __init__(self, config: dict | None = None):
        cfg = config or {}
        fund_cfg = cfg.get("fundamental", {})
        self.pe_low = fund_cfg.get("pe_low", 10)
        self.pe_high = fund_cfg.get("pe_high", 50)
        self.pb_low = fund_cfg.get("pb_low", 1)
        self.pb_high = fund_cfg.get("pb_high", 5)
        self.roe_min = fund_cfg.get("roe_min", 0.08)

    def _safe_float(self, val) -> Optional[float]:
        if val is None:
            return None
        try:
            s = str(val).replace("%", "").replace(",", "").strip()
            if s in ("", "-", "--", "nan"):
                return None
            return float(s)
        except (ValueError, TypeError):
            return None

    def analyze(self, code: str, name: str, fundamental_data: dict) -> FundamentalReport:
        report = FundamentalReport(code=code, name=name, metrics=fundamental_data)
        score = 50.0
        signals = []
        risks = []

        pe = self._safe_float(fundamental_data.get("市盈率-动态", fundamental_data.get("市盈率", None)))
        pb = self._safe_float(fundamental_data.get("市净率", None))
        roe = self._safe_float(fundamental_data.get("ROE", None))
        if roe and roe > 1:
            roe = roe / 100

        total_mv = self._safe_float(fundamental_data.get("总市值", None))
        gross_margin = self._safe_float(fundamental_data.get("毛利率", None))
        debt_ratio = self._safe_float(fundamental_data.get("资产负债率", None))

        # PE 估值分析
        if pe is not None:
            if pe < 0:
                risks.append("市盈率为负，公司亏损")
                score -= 15
            elif pe < self.pe_low:
                signals.append(f"PE={pe:.1f}，估值偏低，可能存在价值洼地")
                score += 10
            elif pe > self.pe_high:
                risks.append(f"PE={pe:.1f}，估值偏高，注意泡沫风险")
                score -= 10
            else:
                signals.append(f"PE={pe:.1f}，估值合理")

        # PB 分析
        if pb is not None:
            if pb < self.pb_low:
                signals.append(f"PB={pb:.2f}，破净或低市净率，安全边际较高")
                score += 8
            elif pb > self.pb_high:
                risks.append(f"PB={pb:.2f}，市净率偏高")
                score -= 5

        # ROE 盈利能力
        if roe is not None:
            if roe >= self.roe_min * 2:
                signals.append(f"ROE={roe*100:.1f}%，盈利能力强，优质标的")
                score += 15
            elif roe >= self.roe_min:
                signals.append(f"ROE={roe*100:.1f}%，盈利能力尚可")
                score += 5
            else:
                risks.append(f"ROE={roe*100:.1f}%，盈利能力偏弱")
                score -= 10

        # 毛利率
        if gross_margin is not None:
            if gross_margin > 40:
                signals.append(f"毛利率{gross_margin:.1f}%，行业竞争力强")
                score += 8
            elif gross_margin < 15:
                risks.append(f"毛利率仅{gross_margin:.1f}%，利润空间薄")
                score -= 5

        # 负债率
        if debt_ratio is not None:
            if debt_ratio > 70:
                risks.append(f"资产负债率{debt_ratio:.1f}%，财务杠杆较高")
                score -= 10
            elif debt_ratio < 40:
                signals.append(f"资产负债率{debt_ratio:.1f}%，财务结构稳健")
                score += 5

        # 市值
        if total_mv is not None:
            mv_yi = total_mv / 1e8 if total_mv > 1e6 else total_mv
            if mv_yi < 50:
                signals.append(f"小盘股(市值{mv_yi:.0f}亿)，弹性大但风险也高")
            elif mv_yi > 3000:
                signals.append(f"大盘蓝筹(市值{mv_yi:.0f}亿)，稳定性较好")

        score = max(0, min(100, score))

        if score >= 70:
            report.rating = "偏多"
        elif score >= 55:
            report.rating = "中性偏多"
        elif score >= 40:
            report.rating = "中性"
        elif score >= 25:
            report.rating = "中性偏空"
        else:
            report.rating = "偏空"

        report.score = score
        report.signals = signals
        report.risks = risks
        report.summary = self._generate_summary(report)
        return report

    def _generate_summary(self, report: FundamentalReport) -> str:
        parts = [f"【{report.name}({report.code})】基本面评分: {report.score:.0f}/100 ({report.rating})"]
        if report.signals:
            parts.append("亮点: " + "; ".join(report.signals[:3]))
        if report.risks:
            parts.append("风险: " + "; ".join(report.risks[:3]))
        return "\n".join(parts)
