"""百度指数爬虫系统"""

__version__ = "1.0.0"

# 导入日志配置函数
from src.logger import setup_logging, setup_logging_from_config, get_logger

# 导入核心模块
from src.browser_scraper import BrowserScraper
from src.city_code_manager import CityCodeManager
from src.config_manager import ConfigManager
from src.data_store import DataStore
from src.task_manager import TaskManager, Task, TaskStatus, TaskReport

# 导入CLI
from src.cli import main as cli_main

# 默认日志配置（可以被显式调用覆盖）
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

__all__ = [
    'setup_logging', 'setup_logging_from_config', 'get_logger',
    'BrowserScraper', 'CityCodeManager', 'ConfigManager', 'DataStore',
    'TaskManager', 'Task', 'TaskStatus', 'TaskReport',
    'cli_main'
]
