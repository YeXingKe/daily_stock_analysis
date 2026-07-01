"""配置加载模块"""

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def load_yaml_config() -> dict[str, Any]:
    config_path = ROOT_DIR / "config.yaml"
    if not config_path.exists():
        return {}
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class Config:
    """全局配置"""

    def __init__(self):
        self.yaml = load_yaml_config()
        self.root_dir = ROOT_DIR
        self.output_dir = ROOT_DIR / "output"
        self.output_dir.mkdir(exist_ok=True)

        # LLM
        self.llm_api_key = os.getenv("LLM_API_KEY", "")
        self.llm_base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        self.llm_model = os.getenv("LLM_MODEL", "gpt-4o")

        # 微信推送
        self.pushplus_token = os.getenv("PUSHPLUS_TOKEN", "")
        self.wechat_webhook_url = os.getenv("WECHAT_WEBHOOK_URL", "")

        # 自选股
        watchlist_str = os.getenv("WATCHLIST", "600519,000858")
        self.watchlist = [c.strip() for c in watchlist_str.split(",") if c.strip()]

        # 调度
        self.schedule_hour = int(os.getenv("SCHEDULE_HOUR", "8"))
        self.schedule_minute = int(os.getenv("SCHEDULE_MINUTE", "30"))

        self.log_level = os.getenv("LOG_LEVEL", "INFO")

    @property
    def news_config(self) -> dict:
        return self.yaml.get("news", {})

    @property
    def analysis_config(self) -> dict:
        return self.yaml.get("analysis", {})

    @property
    def llm_config(self) -> dict:
        return self.yaml.get("llm", {})

    @property
    def viz_config(self) -> dict:
        return self.yaml.get("visualization", {})


config = Config()
