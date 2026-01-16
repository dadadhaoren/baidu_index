"""错误处理器测试

测试错误类型定义和错误处理策略。

需求：7.1, 7.2, 7.5
"""

import pytest
from src.error_handler import (
    # 错误类型
    BaiduIndexError,
    RetryableError,
    NonRetryableError,
    NetworkError,
    RateLimitError,
    AuthenticationError,
    ParseError,
    ConfigError,
    MaxRetriesExceeded,
    CityCodeError,
    ScraperError,
    # 错误处理器
    ErrorHandler,
    ErrorAction
)


class TestErrorTypes:
    """测试错误类型定义"""
    
    def test_error_hierarchy(self):
        """测试错误类型继承关系"""
        # 可重试错误
        assert issubclass(NetworkError, RetryableError)
        assert issubclass(RateLimitError, RetryableError)
        assert issubclass(RetryableError, BaiduIndexError)
        
        # 不可重试错误
        assert issubclass(AuthenticationError, NonRetryableError)
        assert issubclass(ParseError, NonRetryableError)
        assert issubclass(ConfigError, NonRetryableError)
        assert issubclass(NonRetryableError, BaiduIndexError)
        
        # 其他错误
        assert issubclass(MaxRetriesExceeded, BaiduIndexError)
        assert issubclass(CityCodeError, BaiduIndexError)
        assert issubclass(ScraperError, BaiduIndexError)
    
    def test_network_error_creation(self):
        """测试NetworkError创建"""
        error = NetworkError("连接超时")
        assert str(error) == "连接超时"
        assert isinstance(error, RetryableError)
    
    def test_rate_limit_error_creation(self):
        """测试RateLimitError创建"""
        error = RateLimitError("请求频率过高")
        assert str(error) == "请求频率过高"
        assert isinstance(error, RetryableError)
    
    def test_authentication_error_creation(self):
        """测试AuthenticationError创建"""
        error = AuthenticationError("BDUSS无效")
        assert str(error) == "BDUSS无效"
        assert isinstance(error, NonRetryableError)
    
    def test_parse_error_creation(self):
        """测试ParseError创建"""
        error = ParseError("JSON格式错误")
        assert str(error) == "JSON格式错误"
        assert isinstance(error, NonRetryableError)
    
    def test_config_error_creation(self):
        """测试ConfigError创建"""
        error = ConfigError("配置文件格式错误")
        assert str(error) == "配置文件格式错误"
        assert isinstance(error, NonRetryableError)


class TestErrorHandler:
    """测试错误处理器"""
    
    def test_init(self):
        """测试初始化"""
        handler = ErrorHandler()
        assert handler.max_retries == 3
        
        handler = ErrorHandler(max_retries=5)
        assert handler.max_retries == 5
    
    def test_is_retryable_network_error(self):
        """测试NetworkError是否可重试"""
        handler = ErrorHandler()
        error = NetworkError("连接超时")
        assert handler.is_retryable(error) is True
    
    def test_is_retryable_rate_limit_error(self):
        """测试RateLimitError是否可重试"""
        handler = ErrorHandler()
        error = RateLimitError("请求频率过高")
        assert handler.is_retryable(error) is True
    
    def test_is_retryable_authentication_error(self):
        """测试AuthenticationError是否可重试"""
        handler = ErrorHandler()
        error = AuthenticationError("BDUSS无效")
        assert handler.is_retryable(error) is False
    
    def test_is_retryable_parse_error(self):
        """测试ParseError是否可重试"""
        handler = ErrorHandler()
        error = ParseError("JSON格式错误")
        assert handler.is_retryable(error) is False
    
    def test_is_retryable_config_error(self):
        """测试ConfigError是否可重试"""
        handler = ErrorHandler()
        error = ConfigError("配置文件格式错误")
        assert handler.is_retryable(error) is False
    
    def test_handle_authentication_error(self):
        """测试处理认证错误"""
        handler = ErrorHandler()
        error = AuthenticationError("BDUSS无效")
        action = handler.handle_error(error, {})
        assert action == ErrorAction.ABORT
    
    def test_handle_config_error(self):
        """测试处理配置错误"""
        handler = ErrorHandler()
        error = ConfigError("配置文件格式错误")
        action = handler.handle_error(error, {})
        assert action == ErrorAction.ABORT
    
    def test_handle_network_error_retry(self):
        """测试处理网络错误（重试）"""
        handler = ErrorHandler()
        error = NetworkError("连接超时")
        action = handler.handle_error(error, {'retry_count': 0})
        assert action == ErrorAction.RETRY
    
    def test_handle_network_error_skip(self):
        """测试处理网络错误（跳过）"""
        handler = ErrorHandler()
        error = NetworkError("连接超时")
        action = handler.handle_error(error, {'retry_count': 3})
        assert action == ErrorAction.SKIP
    
    def test_handle_rate_limit_error_retry(self):
        """测试处理反爬限制错误（重试）"""
        handler = ErrorHandler()
        error = RateLimitError("请求频率过高")
        action = handler.handle_error(error, {'retry_count': 0})
        assert action == ErrorAction.RETRY
    
    def test_handle_rate_limit_error_skip(self):
        """测试处理反爬限制错误（跳过）"""
        handler = ErrorHandler()
        error = RateLimitError("请求频率过高")
        action = handler.handle_error(error, {'retry_count': 3})
        assert action == ErrorAction.SKIP
    
    def test_handle_parse_error(self):
        """测试处理解析错误"""
        handler = ErrorHandler()
        error = ParseError("JSON格式错误")
        action = handler.handle_error(error, {})
        assert action == ErrorAction.SKIP
    
    def test_handle_error_with_context(self):
        """测试带上下文的错误处理"""
        handler = ErrorHandler()
        error = NetworkError("连接超时")
        context = {
            'retry_count': 0,
            'keyword': '旅游',
            'city': '广州',
            'year': 2023
        }
        action = handler.handle_error(error, context)
        assert action == ErrorAction.RETRY
    
    def test_format_error_message_authentication(self):
        """测试格式化认证错误消息"""
        handler = ErrorHandler()
        error = AuthenticationError("BDUSS无效")
        message = handler.format_error_message(error)
        assert "认证错误" in message
        assert "BDUSS凭证" in message
    
    def test_format_error_message_network(self):
        """测试格式化网络错误消息"""
        handler = ErrorHandler()
        error = NetworkError("连接超时")
        message = handler.format_error_message(error)
        assert "网络错误" in message
    
    def test_format_error_message_rate_limit(self):
        """测试格式化反爬限制错误消息"""
        handler = ErrorHandler()
        error = RateLimitError("请求频率过高")
        message = handler.format_error_message(error)
        assert "反爬限制" in message
    
    def test_format_error_message_parse(self):
        """测试格式化解析错误消息"""
        handler = ErrorHandler()
        error = ParseError("JSON格式错误")
        message = handler.format_error_message(error)
        assert "数据解析错误" in message
    
    def test_format_error_message_config(self):
        """测试格式化配置错误消息"""
        handler = ErrorHandler()
        error = ConfigError("配置文件格式错误")
        message = handler.format_error_message(error)
        assert "配置错误" in message
    
    def test_format_error_message_with_context(self):
        """测试带上下文的错误消息格式化"""
        handler = ErrorHandler()
        error = NetworkError("连接超时")
        context = {
            'keyword': '旅游',
            'city': '广州',
            'year': 2023
        }
        message = handler.format_error_message(error, context)
        assert "旅游" in message
        assert "广州" in message
        assert "2023" in message
    
    def test_should_abort_batch_authentication_error(self):
        """测试认证错误是否应中止批量任务"""
        handler = ErrorHandler()
        error = AuthenticationError("BDUSS无效")
        assert handler.should_abort_batch(error) is True
    
    def test_should_abort_batch_config_error(self):
        """测试配置错误是否应中止批量任务"""
        handler = ErrorHandler()
        error = ConfigError("配置文件格式错误")
        assert handler.should_abort_batch(error) is True
    
    def test_should_abort_batch_network_error(self):
        """测试网络错误是否应中止批量任务"""
        handler = ErrorHandler()
        error = NetworkError("连接超时")
        assert handler.should_abort_batch(error) is False
    
    def test_should_abort_batch_parse_error(self):
        """测试解析错误是否应中止批量任务"""
        handler = ErrorHandler()
        error = ParseError("JSON格式错误")
        assert handler.should_abort_batch(error) is False
    
    def test_should_abort_batch_rate_limit_error(self):
        """测试反爬限制错误是否应中止批量任务"""
        handler = ErrorHandler()
        error = RateLimitError("请求频率过高")
        assert handler.should_abort_batch(error) is False


class TestErrorActionEnum:
    """测试ErrorAction枚举"""
    
    def test_error_action_values(self):
        """测试ErrorAction枚举值"""
        assert ErrorAction.RETRY.value == "retry"
        assert ErrorAction.SKIP.value == "skip"
        assert ErrorAction.ABORT.value == "abort"
    
    def test_error_action_comparison(self):
        """测试ErrorAction枚举比较"""
        assert ErrorAction.RETRY == ErrorAction.RETRY
        assert ErrorAction.RETRY != ErrorAction.SKIP
        assert ErrorAction.SKIP != ErrorAction.ABORT


class TestErrorRecoveryLogic:
    """测试错误恢复逻辑
    
    需求：7.1, 7.2
    """
    
    def test_retry_count_progression_network_error(self):
        """测试网络错误重试次数递增直到跳过"""
        handler = ErrorHandler(max_retries=3)
        error = NetworkError("连接超时")
        
        # 第1次重试
        action = handler.handle_error(error, {'retry_count': 0})
        assert action == ErrorAction.RETRY
        
        # 第2次重试
        action = handler.handle_error(error, {'retry_count': 1})
        assert action == ErrorAction.RETRY
        
        # 第3次重试
        action = handler.handle_error(error, {'retry_count': 2})
        assert action == ErrorAction.RETRY
        
        # 达到上限，跳过
        action = handler.handle_error(error, {'retry_count': 3})
        assert action == ErrorAction.SKIP
    
    def test_retry_count_progression_rate_limit_error(self):
        """测试反爬限制错误重试次数递增直到跳过"""
        handler = ErrorHandler(max_retries=3)
        error = RateLimitError("请求频率过高")
        
        # 第1次重试
        action = handler.handle_error(error, {'retry_count': 0})
        assert action == ErrorAction.RETRY
        
        # 第2次重试
        action = handler.handle_error(error, {'retry_count': 1})
        assert action == ErrorAction.RETRY
        
        # 第3次重试
        action = handler.handle_error(error, {'retry_count': 2})
        assert action == ErrorAction.RETRY
        
        # 达到上限，跳过
        action = handler.handle_error(error, {'retry_count': 3})
        assert action == ErrorAction.SKIP
    
    def test_custom_max_retries(self):
        """测试自定义最大重试次数"""
        handler = ErrorHandler(max_retries=5)
        error = NetworkError("连接超时")
        
        # 在自定义上限内应该重试
        action = handler.handle_error(error, {'retry_count': 4})
        assert action == ErrorAction.RETRY
        
        # 达到自定义上限，跳过
        action = handler.handle_error(error, {'retry_count': 5})
        assert action == ErrorAction.SKIP
    
    def test_handle_error_with_none_context(self):
        """测试context为None时的错误处理"""
        handler = ErrorHandler()
        
        # 网络错误，context为None应该默认retry_count=0
        error = NetworkError("连接超时")
        action = handler.handle_error(error, None)
        assert action == ErrorAction.RETRY
        
        # 认证错误，context为None也应该中止
        error = AuthenticationError("BDUSS无效")
        action = handler.handle_error(error, None)
        assert action == ErrorAction.ABORT
    
    def test_handle_unknown_error_type(self):
        """测试处理未知错误类型"""
        handler = ErrorHandler()
        
        # 普通Exception应该被跳过
        error = Exception("未知错误")
        action = handler.handle_error(error, {'retry_count': 0})
        assert action == ErrorAction.SKIP
    
    def test_handle_max_retries_exceeded_error(self):
        """测试处理MaxRetriesExceeded错误"""
        handler = ErrorHandler()
        error = MaxRetriesExceeded("超过最大重试次数")
        
        # MaxRetriesExceeded是BaiduIndexError但不是RetryableError或NonRetryableError
        # 应该被跳过
        action = handler.handle_error(error, {'retry_count': 0})
        assert action == ErrorAction.SKIP
    
    def test_handle_city_code_error(self):
        """测试处理CityCodeError错误"""
        handler = ErrorHandler()
        error = CityCodeError("城市编码不存在")
        
        # CityCodeError是BaiduIndexError但不是RetryableError或NonRetryableError
        # 应该被跳过
        action = handler.handle_error(error, {'retry_count': 0})
        assert action == ErrorAction.SKIP
    
    def test_handle_scraper_error(self):
        """测试处理ScraperError错误"""
        handler = ErrorHandler()
        error = ScraperError("爬虫错误")
        
        # ScraperError是BaiduIndexError但不是RetryableError或NonRetryableError
        # 应该被跳过
        action = handler.handle_error(error, {'retry_count': 0})
        assert action == ErrorAction.SKIP
    
    def test_format_error_message_unknown_error(self):
        """测试格式化未知错误类型的消息"""
        handler = ErrorHandler()
        error = Exception("未知错误")
        message = handler.format_error_message(error)
        
        # 未知错误应该显示错误类型和消息
        assert "Exception" in message
        assert "未知错误" in message
    
    def test_should_abort_batch_other_errors(self):
        """测试其他错误类型是否应中止批量任务"""
        handler = ErrorHandler()
        
        # MaxRetriesExceeded不应中止批量任务
        assert handler.should_abort_batch(MaxRetriesExceeded("超过上限")) is False
        
        # CityCodeError不应中止批量任务
        assert handler.should_abort_batch(CityCodeError("城市不存在")) is False
        
        # ScraperError不应中止批量任务
        assert handler.should_abort_batch(ScraperError("爬虫错误")) is False
        
        # 普通Exception不应中止批量任务
        assert handler.should_abort_batch(Exception("未知错误")) is False
