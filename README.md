# 📊 股票日常分析系统

资深 A 股操盘手视角的智能股票分析工具，集成财经新闻抓取、基本面/技术面分析、AI 深度研判、微信定时推送和可视化仪表盘。

## ✨ 功能特性

| 模块 | 功能 |
|------|------|
| 📰 **新闻抓取** | 东方财富、财联社、Reuters、CNBC 等国内外财经资讯 |
| 📈 **基本面分析** | PE/PB/ROE/毛利率/负债率等多维度评分 |
| 🎯 **买卖信号** | MA/MACD/RSI/布林带/量价关系综合研判 |
| 🧠 **AI 分析** | 接入 OpenAI 兼容 API（Cursor/DeepSeek/通义等）深度分析 |
| 📱 **微信推送** | PushPlus / 企业微信 Webhook 定时推送日报 |
| 📊 **可视化** | K 线图、评分雷达图、Streamlit 交互仪表盘 |

## 🚀 快速开始

### 1. 安装依赖

```bash
cd daily_stock_analysis
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
# LLM API (必填，用于 AI 深度分析)
LLM_API_KEY=your_api_key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o

# 微信推送 (可选)
PUSHPLUS_TOKEN=your_token

# 自选股
WATCHLIST=600519,000858,601318,300750

# 定时推送时间
SCHEDULE_HOUR=8
SCHEDULE_MINUTE=30
```

### 3. 运行

```bash
# 立即分析自选股
python main.py

# 分析并推送到微信
python main.py --push

# 分析单只股票
python main.py --code 600519

# 启动可视化仪表盘
python main.py --dashboard

# 启动定时调度 (工作日自动推送)
python main.py --schedule
```

## 📁 项目结构

```
daily_stock_analysis/
├── main.py                 # 主入口
├── config.yaml             # 分析参数配置
├── .env.example            # 环境变量模板
├── requirements.txt        # 依赖
├── src/
│   ├── config.py           # 配置加载
│   ├── engine.py           # 分析引擎 (编排所有模块)
│   ├── scheduler.py        # 定时调度
│   ├── data/
│   │   └── fetcher.py      # 新闻 & 行情数据抓取
│   ├── analysis/
│   │   ├── fundamental.py  # 基本面分析
│   │   └── trading.py      # 买卖信号分析
│   ├── llm/
│   │   └── analyzer.py     # AI 大模型分析
│   ├── notification/
│   │   └── wechat.py       # 微信推送
│   └── visualization/
│       ├── charts.py       # 图表生成
│       └── dashboard.py    # Streamlit 仪表盘
├── output/                 # 分析报告 & 图表输出
└── logs/                   # 运行日志
```

## ⚙️ 配置说明

### LLM API 配置

支持所有 OpenAI 兼容接口：

| 服务商 | LLM_BASE_URL | LLM_MODEL |
|--------|-------------|-----------|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` |
| 通义千问 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| Cursor | 使用对应 API 地址 | 对应模型名 |

### 微信推送配置

**方式一：PushPlus（推荐，个人微信接收）**

1. 访问 [PushPlus](https://www.pushplus.plus/) 注册
2. 获取 Token 填入 `PUSHPLUS_TOKEN`

**方式二：企业微信 Webhook**

1. 创建企业微信群机器人
2. 获取 Webhook URL 填入 `WECHAT_WEBHOOK_URL`

### 分析参数

编辑 `config.yaml` 可调整：

- 新闻源开关
- 基本面阈值 (PE/PB/ROE)
- 技术指标参数 (MA/RSI/MACD)
- 图表样式

## 📊 分析报告示例

系统生成的报告包含：

1. **市场概况** — 主要指数 + 北向资金
2. **重要资讯** — 国内外财经新闻摘要
3. **AI 市场研判** — 大盘趋势、板块热点、仓位建议
4. **个股深度分析** — 基本面评分 + 技术信号 + 操作建议

## ⚠️ 免责声明

本工具仅供学习和研究使用，不构成任何投资建议。股市有风险，投资需谨慎。使用本工具产生的任何投资决策及其后果，由使用者自行承担。

## 📄 License

MIT
