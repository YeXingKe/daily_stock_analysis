"""Streamlit 可视化仪表盘"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.config import config
from src.engine import AnalysisEngine


def run_dashboard():
    st.set_page_config(
        page_title="股票日常分析",
        page_icon="📊",
        layout="wide",
    )

    st.title("📊 股票日常分析系统")
    st.caption("资深操盘手视角 | AI 驱动 | 实时数据")

    engine = AnalysisEngine()

    # 侧边栏
    with st.sidebar:
        st.header("⚙️ 配置")
        watchlist_input = st.text_input(
            "自选股 (逗号分隔)",
            value=",".join(config.watchlist),
        )
        watchlist = [c.strip() for c in watchlist_input.split(",") if c.strip()]

        st.divider()
        if st.button("🔄 立即分析", type="primary", use_container_width=True):
            st.session_state["run_analysis"] = True

        st.divider()
        st.markdown("### 系统状态")
        st.markdown(f"- LLM: {'✅ 已配置' if engine.llm.is_available else '❌ 未配置'}")
        st.markdown(f"- 微信推送: {'✅ 已配置' if engine.pusher.is_available else '❌ 未配置'}")

    if st.session_state.get("run_analysis") or "results" not in st.session_state:
        with st.spinner("正在抓取数据并分析..."):
            results = engine.run_full_analysis(watchlist)
            st.session_state["results"] = results
            st.session_state["run_analysis"] = False

    results = st.session_state.get("results")
    if not results:
        st.info("点击侧边栏「立即分析」开始")
        return

    # 市场概况
    st.header("📈 市场概况")
    indices = results.get("indices", {})
    if indices:
        cols = st.columns(len(indices))
        for i, (name, data) in enumerate(indices.items()):
            delta_color = "normal" if data["change_pct"] >= 0 else "inverse"
            cols[i].metric(
                name,
                f"{data['price']:.2f}",
                f"{data['change_pct']:+.2f}%",
                delta_color=delta_color,
            )

    north_flow = results.get("north_flow", {})
    if north_flow:
        flow = north_flow.get("net_flow", 0)
        direction = "净流入" if flow > 0 else "净流出"
        st.info(f"💰 北向资金{direction}: **{abs(flow):.2f}** 亿")

    # 新闻
    st.header("📰 财经资讯")
    news_items = results.get("news", [])
    for n in news_items[:10]:
        with st.expander(f"[{n.source}] {n.title}"):
            st.write(n.content or "暂无详情")
            if n.url:
                st.markdown(f"[查看原文]({n.url})")

    # 个股分析
    st.header("📋 自选股分析")
    stock_results = results.get("stocks", [])
    for sr in stock_results:
        with st.container():
            col1, col2, col3 = st.columns([2, 1, 1])
            with col1:
                st.subheader(f"{sr['name']} ({sr['code']})")
                if sr.get("quote"):
                    q = sr["quote"]
                    st.write(f"现价: **{q.price:.2f}** | 涨跌: **{q.change_pct:+.2f}%**")
            with col2:
                fund = sr.get("fundamental_report")
                if fund:
                    st.metric("基本面评分", f"{fund.score:.0f}", fund.rating)
            with col3:
                trade = sr.get("trade_signal")
                if trade:
                    action_color = {
                        "买入": "🟢", "加仓": "🟢", "卖出": "🔴",
                        "减仓": "🟡", "观望": "⚪",
                    }
                    emoji = action_color.get(trade.action, "⚪")
                    st.metric("操作建议", f"{emoji} {trade.action}", f"置信度 {trade.confidence*100:.0f}%")

            tab1, tab2, tab3 = st.tabs(["基本面", "技术面", "AI 分析"])
            with tab1:
                if fund:
                    st.write(fund.summary)
                    if fund.signals:
                        st.success("亮点: " + " | ".join(fund.signals))
                    if fund.risks:
                        st.warning("风险: " + " | ".join(fund.risks))
            with tab2:
                if trade:
                    st.write(trade.summary)
            with tab3:
                ai_text = sr.get("ai_analysis", "")
                if ai_text:
                    st.markdown(ai_text)
                else:
                    st.info("配置 LLM_API_KEY 后启用 AI 深度分析")

            chart_path = sr.get("chart_path", "")
            if chart_path and Path(chart_path).exists():
                import streamlit.components.v1 as components
                with open(chart_path, encoding="utf-8") as f:
                    components.html(f.read(), height=500, scrolling=True)

            st.divider()

    # 推送按钮
    st.header("📤 推送报告")
    if st.button("推送到微信"):
        report = results.get("report", "")
        if report:
            success = engine.pusher.push_daily_report(report)
            if success:
                st.success("推送成功!")
            else:
                st.warning("推送失败或未配置，报告已保存到 output 目录")
        else:
            st.error("无报告内容")


if __name__ == "__main__":
    run_dashboard()
