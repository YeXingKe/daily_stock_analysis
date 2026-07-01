"""微信消息推送模块"""

import json
from datetime import datetime

import requests
from loguru import logger

from src.config import config


class WeChatPusher:
    """微信消息推送 - 支持 PushPlus 和企业微信 Webhook"""

    def __init__(self):
        self.pushplus_token = config.pushplus_token
        self.wechat_webhook_url = config.wechat_webhook_url

    @property
    def is_available(self) -> bool:
        return bool(
            (self.pushplus_token and self.pushplus_token != "your_pushplus_token")
            or self.wechat_webhook_url
        )

    def push(self, title: str, content: str, template: str = "markdown") -> bool:
        success = False
        if self.pushplus_token and self.pushplus_token != "your_pushplus_token":
            success = self._push_pushplus(title, content, template) or success
        if self.wechat_webhook_url:
            success = self._push_wecom(title, content) or success

        if not self.is_available:
            logger.warning("微信推送未配置，跳过推送")
            self._save_local(title, content)
            return False
        return success

    def _push_pushplus(self, title: str, content: str, template: str) -> bool:
        url = "http://www.pushplus.plus/send"
        payload = {
            "token": self.pushplus_token,
            "title": title,
            "content": content,
            "template": template,
        }
        try:
            resp = requests.post(url, json=payload, timeout=15)
            data = resp.json()
            if data.get("code") == 200:
                logger.info("PushPlus 推送成功")
                return True
            logger.error(f"PushPlus 推送失败: {data.get('msg', resp.text)}")
        except Exception as e:
            logger.error(f"PushPlus 推送异常: {e}")
        return False

    def _push_wecom(self, title: str, content: str) -> bool:
        # 企业微信 markdown 限制 4096 字节
        md_content = content[:4000] if len(content) > 4000 else content
        payload = {
            "msgtype": "markdown",
            "markdown": {"content": f"## {title}\n\n{md_content}"},
        }
        try:
            resp = requests.post(
                self.wechat_webhook_url,
                json=payload,
                timeout=15,
            )
            data = resp.json()
            if data.get("errcode") == 0:
                logger.info("企业微信推送成功")
                return True
            logger.error(f"企业微信推送失败: {data.get('errmsg', resp.text)}")
        except Exception as e:
            logger.error(f"企业微信推送异常: {e}")
        return False

    def _save_local(self, title: str, content: str):
        """未配置推送时保存到本地"""
        output_dir = config.output_dir
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = output_dir / f"report_{timestamp}.md"
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"# {title}\n\n{content}")
        logger.info(f"报告已保存到: {filepath}")

    def push_daily_report(self, report_content: str) -> bool:
        today = datetime.now().strftime("%Y-%m-%d")
        title = f"📊 每日股票分析 | {today}"
        return self.push(title, report_content)

    def push_alert(self, stock_name: str, action: str, detail: str) -> bool:
        title = f"⚡ {stock_name} {action}信号"
        content = f"**{stock_name}** 触发 **{action}** 信号\n\n{detail}"
        return self.push(title, content)
