"""日志系统测试

测试日志配置和功能。
"""

import pytest
import logging
import os
from pathlib import Path
import tempfile
import shutil

from src.logger import (
    setup_logging,
    setup_logging_from_config,
    get_logger,
    set_log_level
)
from src.config_manager import ConfigManager


class TestLoggingSetup:
    """测试日志系统配置"""
    
    def setup_method(self):
        """每个测试前清理日志配置"""
        # 清除所有处理器
        root_logger = logging.getLogger()
        root_logger.handlers.clear()
        root_logger.setLevel(logging.WARNING)
        
        # 创建临时目录用于测试
        self.temp_dir = tempfile.mkdtemp()
        self.test_log_file = os.path.join(self.temp_dir, "test.log")
    
    def teardown_method(self):
        """每个测试后清理"""
        # 清除所有处理器
        root_logger = logging.getLogger()
        root_logger.handlers.clear()
        
        # 删除临时目录
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_setup_logging_basic(self):
        """测试基础日志配置"""
        setup_logging(
            log_file=self.test_log_file,
            log_level="INFO",
            console_output=False,
            file_output=True
        )
        
        # 验证日志文件被创建
        logger = get_logger(__name__)
        logger.info("测试消息")
        
        # 强制刷新日志
        for handler in logging.getLogger().handlers:
            handler.flush()
        
        assert os.path.exists(self.test_log_file)
        
        # 验证日志内容
        with open(self.test_log_file, 'r', encoding='utf-8') as f:
            content = f.read()
            assert "测试消息" in content
            assert "INFO" in content
    
    def test_log_levels(self):
        """测试不同日志级别"""
        setup_logging(
            log_file=self.test_log_file,
            log_level="DEBUG",
            console_output=False,
            file_output=True
        )
        
        logger = get_logger(__name__)
        
        # 记录不同级别的日志
        logger.debug("DEBUG消息")
        logger.info("INFO消息")
        logger.warning("WARNING消息")
        logger.error("ERROR消息")
        logger.critical("CRITICAL消息")
        
        # 强制刷新
        for handler in logging.getLogger().handlers:
            handler.flush()
        
        # 验证所有级别都被记录
        with open(self.test_log_file, 'r', encoding='utf-8') as f:
            content = f.read()
            assert "DEBUG消息" in content
            assert "INFO消息" in content
            assert "WARNING消息" in content
            assert "ERROR消息" in content
            assert "CRITICAL消息" in content
    
    def test_log_level_filtering(self):
        """测试日志级别过滤"""
        setup_logging(
            log_file=self.test_log_file,
            log_level="WARNING",
            console_output=False,
            file_output=True
        )
        
        logger = get_logger(__name__)
        
        # 记录不同级别的日志
        logger.debug("DEBUG消息")
        logger.info("INFO消息")
        logger.warning("WARNING消息")
        logger.error("ERROR消息")
        
        # 强制刷新
        for handler in logging.getLogger().handlers:
            handler.flush()
        
        # 验证只有WARNING及以上级别被记录
        with open(self.test_log_file, 'r', encoding='utf-8') as f:
            content = f.read()
            assert "DEBUG消息" not in content
            assert "INFO消息" not in content
            assert "WARNING消息" in content
            assert "ERROR消息" in content
    
    def test_get_logger(self):
        """测试获取日志记录器"""
        logger1 = get_logger("module1")
        logger2 = get_logger("module2")
        
        assert logger1.name == "module1"
        assert logger2.name == "module2"
        assert logger1 is not logger2
    
    def test_set_log_level(self):
        """测试动态设置日志级别"""
        setup_logging(
            log_file=self.test_log_file,
            log_level="INFO",
            console_output=False,
            file_output=True
        )
        
        logger = get_logger(__name__)
        
        # INFO级别下，DEBUG不会被记录
        logger.debug("DEBUG消息1")
        logger.info("INFO消息1")
        
        # 切换到DEBUG级别
        set_log_level("DEBUG")
        
        logger.debug("DEBUG消息2")
        logger.info("INFO消息2")
        
        # 强制刷新
        for handler in logging.getLogger().handlers:
            handler.flush()
        
        # 验证
        with open(self.test_log_file, 'r', encoding='utf-8') as f:
            content = f.read()
            assert "DEBUG消息1" not in content  # 切换前的DEBUG不会被记录
            assert "INFO消息1" in content
            assert "DEBUG消息2" in content  # 切换后的DEBUG会被记录
            assert "INFO消息2" in content
    
    def test_log_format(self):
        """测试日志格式"""
        setup_logging(
            log_file=self.test_log_file,
            log_level="INFO",
            console_output=False,
            file_output=True
        )
        
        logger = get_logger("test_module")
        logger.info("测试格式")
        
        # 强制刷新
        for handler in logging.getLogger().handlers:
            handler.flush()
        
        # 验证日志格式包含时间、级别、模块名、消息
        with open(self.test_log_file, 'r', encoding='utf-8') as f:
            content = f.read()
            # 格式：YYYY-MM-DD HH:MM:SS - LEVEL - MODULE - MESSAGE
            assert " - INFO - " in content
            assert "test_module" in content
            assert "测试格式" in content
    
    def test_console_and_file_output(self):
        """测试同时输出到控制台和文件"""
        setup_logging(
            log_file=self.test_log_file,
            log_level="INFO",
            console_output=True,
            file_output=True
        )
        
        # 验证有两个处理器（控制台和文件）
        root_logger = logging.getLogger()
        assert len(root_logger.handlers) == 2
        
        # 验证处理器类型
        handler_types = [type(h).__name__ for h in root_logger.handlers]
        assert "StreamHandler" in handler_types
        assert "RotatingFileHandler" in handler_types
    
    def test_file_output_only(self):
        """测试仅输出到文件"""
        setup_logging(
            log_file=self.test_log_file,
            log_level="INFO",
            console_output=False,
            file_output=True
        )
        
        # 验证只有一个处理器（文件）
        root_logger = logging.getLogger()
        assert len(root_logger.handlers) == 1
        assert type(root_logger.handlers[0]).__name__ == "RotatingFileHandler"
    
    def test_console_output_only(self):
        """测试仅输出到控制台"""
        setup_logging(
            log_file=self.test_log_file,
            log_level="INFO",
            console_output=True,
            file_output=False
        )
        
        # 验证只有一个处理器（控制台）
        root_logger = logging.getLogger()
        assert len(root_logger.handlers) == 1
        assert type(root_logger.handlers[0]).__name__ == "StreamHandler"
    
    def test_log_directory_creation(self):
        """测试日志目录自动创建"""
        # 使用不存在的目录
        nested_log_file = os.path.join(self.temp_dir, "nested", "dir", "test.log")
        
        setup_logging(
            log_file=nested_log_file,
            log_level="INFO",
            console_output=False,
            file_output=True
        )
        
        logger = get_logger(__name__)
        logger.info("测试")
        
        # 强制刷新
        for handler in logging.getLogger().handlers:
            handler.flush()
        
        # 验证目录和文件都被创建
        assert os.path.exists(os.path.dirname(nested_log_file))
        assert os.path.exists(nested_log_file)


class TestLoggingFromConfig:
    """测试从配置文件加载日志配置"""
    
    def setup_method(self):
        """每个测试前清理"""
        root_logger = logging.getLogger()
        root_logger.handlers.clear()
        root_logger.setLevel(logging.WARNING)
        
        # 创建临时目录
        self.temp_dir = tempfile.mkdtemp()
    
    def teardown_method(self):
        """每个测试后清理"""
        root_logger = logging.getLogger()
        root_logger.handlers.clear()
        
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_setup_from_config(self):
        """测试从配置管理器加载日志配置"""
        # 使用默认配置文件
        config = ConfigManager("config.yaml")
        
        setup_logging_from_config(config)
        
        # 验证日志系统已配置
        root_logger = logging.getLogger()
        assert len(root_logger.handlers) > 0
        
        # 验证日志级别
        expected_level = config.get('logging.level', 'INFO')
        assert root_logger.level == getattr(logging, expected_level.upper())


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
