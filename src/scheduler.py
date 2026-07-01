"""定时调度模块"""

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from src.config import config
from src.engine import AnalysisEngine


def start_scheduler():
    engine = AnalysisEngine()
    scheduler = BlockingScheduler()

    hour = config.schedule_hour
    minute = config.schedule_minute

    scheduler.add_job(
        engine.run_and_push,
        CronTrigger(hour=hour, minute=minute, day_of_week="mon-fri"),
        id="daily_analysis",
        name="每日股票分析推送",
        replace_existing=True,
    )

    logger.info(f"定时任务已启动: 工作日 {hour:02d}:{minute:02d} 执行分析并推送")
    logger.info("按 Ctrl+C 停止")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("调度器已停止")


if __name__ == "__main__":
    start_scheduler()
