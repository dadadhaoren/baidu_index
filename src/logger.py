"""日志系统模块

该模块负责配置和管理系统的日志记录，包括：
- 设置日志级别
- 配置日志文件输出
- 配置日志格式

需求：7.3, 7.4
"""

import logging
import logging.handlers
import os
from pathlib import Path
from typing import Optional


def setup_logging(
    log_file: Optional[str] = None,
    log_level: str = "INFO",
    console_output: bool = True,
    file_output: bool = True,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5
) -> None:
    """配置日志系统
    
    设置日志级别、格式和输出目标（控制台和/或文件）。
    
    Args:
        log_file: 日志文件路径，如果为None则使用默认路径 ./logs/scraper.log
        log_level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        console_output: 是否输出到控制台
        file_output: 是否输出到文件
        max_bytes: 单个日志文件最大字节数（用于日志轮转）
        backup_count: 保留的备份日志文件数量
        
    需求：7.3, 7.4
    
    Examples:
        >>> setup_logging(log_level="DEBUG")
        >>> logger = logging.getLogger(__name__)
        >>> logger.info("测试日志")
    """
    # 获取根日志记录器
    root_logger = logging.getLogger()
    
    # 清除已有的处理器（避免重复配置）
    root_logger.handlers.clear()
    
    # 设置日志级别
    level = getattr(logging, log_level.upper(), logging.INFO)
    root_logger.setLevel(level)
    
    # 定义日志格式
    # 格式：时间 - 日志级别 - 模块名 - 消息
    log_format = '%(asctime)s - %(levelname)s - %(name)s - %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    formatter = logging.Formatter(log_format, datefmt=date_format)
    
    # 配置控制台输出
    if console_output:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)
    
    # 配置文件输出
    if file_output:
        # 使用默认日志文件路径
        if log_file is None:
            log_file = "./logs/scraper.log"
        
        # 确保日志目录存在
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 使用RotatingFileHandler实现日志轮转
        # 当日志文件达到max_bytes时，自动创建新文件
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # 记录日志系统初始化信息
    root_logger.info(f"日志系统初始化完成 - 级别: {log_level}, 文件: {log_file}")


def setup_logging_from_config(config_manager) -> None:
    """从配置管理器加载日志配置
    
    Args:
        config_manager: ConfigManager实例
        
    需求：7.3, 7.4
    
    Examples:
        >>> from src.config_manager import ConfigManager
        >>> config = ConfigManager("config.yaml")
        >>> setup_logging_from_config(config)
    """
    # 从配置文件读取日志配置
    log_level = config_manager.get('logging.level', 'INFO')
    log_file = config_manager.get('logging.file', './logs/scraper.log')
    
    # 配置日志系统
    setup_logging(
        log_file=log_file,
        log_level=log_level,
        console_output=True,
        file_output=True
    )


def get_logger(name: str) -> logging.Logger:
    """获取日志记录器
    
    这是一个便捷函数，用于获取指定名称的日志记录器。
    
    Args:
        name: 日志记录器名称，通常使用 __name__
        
    Returns:
        日志记录器实例
        
    Examples:
        >>> logger = get_logger(__name__)
        >>> logger.info("这是一条信息日志")
    """
    return logging.getLogger(name)


def set_log_level(level: str) -> None:
    """动态设置日志级别
    
    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        
    Examples:
        >>> set_log_level("DEBUG")
    """
    log_level = getattr(logging, level.upper(), logging.INFO)
    logging.getLogger().setLevel(log_level)
    
    # 更新所有处理器的级别
    for handler in logging.getLogger().handlers:
        handler.setLevel(log_level)
    
    logging.info(f"日志级别已更新为: {level}")


# 日志级别常量
DEBUG = "DEBUG"
INFO = "INFO"
WARNING = "WARNING"
ERROR = "ERROR"
CRITICAL = "CRITICAL"
