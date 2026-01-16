"""日志系统使用示例

演示如何配置和使用日志系统。
"""

import sys
import os

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.logger import setup_logging, get_logger, set_log_level
from src.config_manager import ConfigManager


def example_basic_logging():
    """基础日志配置示例"""
    print("=== 基础日志配置示例 ===\n")
    
    # 配置日志系统
    setup_logging(
        log_file="./logs/example.log",
        log_level="INFO",
        console_output=True,
        file_output=True
    )
    
    # 获取日志记录器
    logger = get_logger(__name__)
    
    # 记录不同级别的日志
    logger.debug("这是DEBUG级别日志（默认不显示）")
    logger.info("这是INFO级别日志")
    logger.warning("这是WARNING级别日志")
    logger.error("这是ERROR级别日志")
    logger.critical("这是CRITICAL级别日志")
    
    print("\n日志已记录到 ./logs/example.log\n")


def example_config_based_logging():
    """从配置文件加载日志配置示例"""
    print("=== 从配置文件加载日志配置示例 ===\n")
    
    # 加载配置
    config = ConfigManager("config.yaml")
    
    # 从配置文件设置日志
    from src.logger import setup_logging_from_config
    setup_logging_from_config(config)
    
    # 获取日志记录器
    logger = get_logger(__name__)
    
    logger.info("日志配置已从config.yaml加载")
    logger.info(f"日志级别: {config.get('logging.level', 'INFO')}")
    logger.info(f"日志文件: {config.get('logging.file', './logs/scraper.log')}")
    
    print("\n日志配置已从config.yaml加载\n")


def example_dynamic_log_level():
    """动态调整日志级别示例"""
    print("=== 动态调整日志级别示例 ===\n")
    
    # 初始配置为INFO级别
    setup_logging(log_level="INFO")
    logger = get_logger(__name__)
    
    logger.debug("DEBUG消息（不会显示）")
    logger.info("INFO消息（会显示）")
    
    print("\n切换到DEBUG级别...\n")
    
    # 动态切换到DEBUG级别
    set_log_level("DEBUG")
    
    logger.debug("DEBUG消息（现在会显示）")
    logger.info("INFO消息（仍然会显示）")
    
    print()


def example_module_logging():
    """模块化日志记录示例"""
    print("=== 模块化日志记录示例 ===\n")
    
    setup_logging(log_level="INFO")
    
    # 不同模块使用不同的日志记录器
    logger_main = get_logger("main")
    logger_scraper = get_logger("scraper")
    logger_parser = get_logger("parser")
    
    logger_main.info("主程序启动")
    logger_scraper.info("开始爬取数据")
    logger_parser.info("解析数据中")
    logger_scraper.info("爬取完成")
    logger_main.info("主程序结束")
    
    print()


if __name__ == "__main__":
    # 运行所有示例
    example_basic_logging()
    example_config_based_logging()
    example_dynamic_log_level()
    example_module_logging()
    
    print("所有示例运行完成！")
