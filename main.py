#!/usr/bin/env python3
"""
股票日常分析系统 - 主入口

用法:
  python main.py                  # 立即执行分析
  python main.py --push           # 分析并推送到微信
  python main.py --schedule       # 启动定时调度
  python main.py --dashboard      # 启动可视化仪表盘
  python main.py --code 600519    # 分析单只股票
"""

import argparse
import sys
from pathlib import Path

from loguru import logger

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.config import config
from src.engine import AnalysisEngine


def setup_logging():
    logger.remove()
    logger.add(
        sys.stderr,
        level=config.log_level,
        format="<green>{time:HH:mm:ss}</green> | <level>{level:<7}</level> | {message}",
    )
    log_dir = config.root_dir / "logs"
    log_dir.mkdir(exist_ok=True)
    logger.add(
        log_dir / "app_{time:YYYY-MM-DD}.log",
        rotation="1 day",
        retention="30 days",
        level="DEBUG",
    )


def print_results(results: dict):
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    console = Console()

    # 指数
    indices = results.get("indices", {})
    if indices:
        table = Table(title="📈 市场概况")
        table.add_column("指数", style="cyan")
        table.add_column("点位", justify="right")
        table.add_column("涨跌幅", justify="right")
        for name, data in indices.items():
            color = "red" if data["change_pct"] < 0 else "green"
            table.add_row(name, f"{data['price']:.2f}", f"[{color}]{data['change_pct']:+.2f}%[/{color}]")
        console.print(table)

    # 个股
    for sr in results.get("stocks", []):
        fund = sr.get("fundamental_report")
        trade = sr.get("trade_signal")
        quote = sr.get("quote")

        content = []
        if quote:
            content.append(f"现价: {quote.price:.2f} ({quote.change_pct:+.2f}%)")
        if fund:
            content.append(f"基本面: {fund.score:.0f}/100 ({fund.rating})")
        if trade:
            content.append(f"操作建议: {trade.action} (置信度 {trade.confidence*100:.0f}%)")

        console.print(Panel(
            "\n".join(content),
            title=f"📋 {sr['name']} ({sr['code']})",
            border_style="blue",
        ))

    report_path = results.get("report_path", "")
    if report_path:
        console.print(f"\n📄 完整报告: {report_path}")


def main():
    parser = argparse.ArgumentParser(description="股票日常分析系统")
    parser.add_argument("--push", action="store_true", help="分析后推送到微信")
    parser.add_argument("--schedule", action="store_true", help="启动定时调度")
    parser.add_argument("--dashboard", action="store_true", help="启动 Streamlit 仪表盘")
    parser.add_argument("--code", type=str, help="分析单只股票代码")
    parser.add_argument("--watchlist", type=str, help="自定义自选股 (逗号分隔)")
    args = parser.parse_args()

    setup_logging()

    if args.dashboard:
        import subprocess
        dashboard_path = Path(__file__).parent / "src" / "visualization" / "dashboard.py"
        subprocess.run([sys.executable, "-m", "streamlit", "run", str(dashboard_path)])
        return

    if args.schedule:
        from src.scheduler import start_scheduler
        start_scheduler()
        return

    watchlist = None
    if args.watchlist:
        watchlist = [c.strip() for c in args.watchlist.split(",") if c.strip()]
    elif args.code:
        watchlist = [args.code]

    engine = AnalysisEngine()

    if args.push:
        results = engine.run_and_push(watchlist)
    else:
        results = engine.run_full_analysis(watchlist)

    print_results(results)


if __name__ == "__main__":
    main()
