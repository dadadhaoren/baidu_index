"""错误处理模块

该模块定义了系统中所有的错误类型，并提供统一的错误处理策略。

错误类型：
- AuthenticationError: 认证错误（BDUSS无效或过期）
- NetworkError: 网络错误（连接超时、DNS解析失败等）
- RateLimitError: 反爬限制错误
- ParseError: 数据解析错误
- ConfigError: 配置错误

需求：7.1, 7.2, 7.5
"""

import logging
from typing import Optional
from enum import Enum


# ============================================================================
# 错误类型定义
# ============================================================================

class ErrorAction(Enum):
    """错误处理动作枚举"""
    RETRY = "retry"      # 重试
    SKIP = "skip"        # 跳过
    ABORT = "abort"      # 中止


# 基础错误类
class BaiduIndexError(Exception):
    """百度指数系统基础错误类"""
    pass


# 可重试的错误
class RetryableError(BaiduIndexError):
    """可重试的错误基类"""
    pass


class NetworkError(RetryableError):
    """网络错误（连接超时、DNS解析失败等）
    
    这类错误通常是临时性的，可以通过重试解决。
    
    需求：7.1
    
    Examples:
        >>> raise NetworkError("连接超时")
        Traceback (most recent call last):
        ...
        NetworkError: 连接超时
    """
    pass


class RateLimitError(RetryableError):
    """反爬限制错误
    
    当请求频率过高触发百度的反爬机制时抛出。
    可以通过延长等待时间后重试。
    
    需求：7.1
    
    Examples:
        >>> raise RateLimitError("请求频率过高")
        Traceback (most recent call last):
        ...
        RateLimitError: 请求频率过高
    """
    pass


# 不可重试的错误
class NonRetryableError(BaiduIndexError):
    """不可重试的错误基类"""
    pass


class AuthenticationError(NonRetryableError):
    """认证错误（BDUSS无效或过期）
    
    当BDUSS凭证无效、过期或缺失时抛出。
    需要用户更新凭证，不能通过重试解决。
    
    需求：7.1, 7.2
    
    Examples:
        >>> raise AuthenticationError("BDUSS凭证无效")
        Traceback (most recent call last):
        ...
        AuthenticationError: BDUSS凭证无效
    """
    pass


class ParseError(NonRetryableError):
    """数据解析错误
    
    当响应数据格式异常、数据缺失或无法解析时抛出。
    通常表示API返回了意外的数据格式，不能通过重试解决。
    
    需求：7.1, 7.2
    
    Examples:
        >>> raise ParseError("响应不是有效的JSON格式")
        Traceback (most recent call last):
        ...
        ParseError: 响应不是有效的JSON格式
    """
    pass


class ConfigError(NonRetryableError):
    """配置错误
    
    当配置文件格式错误、参数无效或配置缺失时抛出。
    需要用户修正配置，不能通过重试解决。
    
    需求：7.1, 7.2
    
    Examples:
        >>> raise ConfigError("配置文件格式错误")
        Traceback (most recent call last):
        ...
        ConfigError: 配置文件格式错误
    """
    pass


# 其他错误
class MaxRetriesExceeded(BaiduIndexError):
    """超过最大重试次数
    
    当可重试的错误重试次数超过上限时抛出。
    
    需求：7.1
    """
    pass


class CityCodeError(BaiduIndexError):
    """城市编码错误
    
    当城市名称不存在或城市编码无效时抛出。
    """
    pass


class ScraperError(BaiduIndexError):
    """爬虫错误
    
    通用的爬虫错误，用于包装其他未分类的错误。
    """
    pass


# ============================================================================
# 错误处理器
# ============================================================================

class ErrorHandler:
    """错误处理器
    
    根据错误类型决定处理策略（重试、跳过或中止）。
    
    需求：7.1, 7.2, 7.5
    
    Examples:
        >>> handler = ErrorHandler()
        >>> action = handler.handle_error(NetworkError("连接超时"), {'retry_count': 0})
        >>> action == ErrorAction.RETRY
        True
        
        >>> action = handler.handle_error(AuthenticationError("凭证无效"), {})
        >>> action == ErrorAction.ABORT
        True
    """
    
    def __init__(self, max_retries: int = 3):
        """初始化错误处理器
        
        Args:
            max_retries: 最大重试次数，默认3次
            
        需求：7.1
        """
        self.max_retries = max_retries
        self.logger = logging.getLogger(__name__)
    
    def is_retryable(self, error: Exception) -> bool:
        """判断错误是否可重试
        
        Args:
            error: 异常对象
            
        Returns:
            True 表示可重试，False 表示不可重试
            
        需求：7.1
        
        Examples:
            >>> handler = ErrorHandler()
            >>> handler.is_retryable(NetworkError("连接超时"))
            True
            >>> handler.is_retryable(AuthenticationError("凭证无效"))
            False
        """
        return isinstance(error, RetryableError)
    
    def handle_error(
        self,
        error: Exception,
        context: Optional[dict] = None
    ) -> ErrorAction:
        """根据错误类型决定处理策略
        
        Args:
            error: 异常对象
            context: 错误上下文信息，包含：
                - retry_count: 当前重试次数
                - keyword: 关键词（可选）
                - city: 城市（可选）
                - year: 年份（可选）
                
        Returns:
            ErrorAction: 处理动作（RETRY、SKIP、ABORT）
            
        需求：7.1, 7.2, 7.5
        
        Examples:
            >>> handler = ErrorHandler()
            >>> handler.handle_error(NetworkError("超时"), {'retry_count': 0})
            <ErrorAction.RETRY: 'retry'>
            
            >>> handler.handle_error(NetworkError("超时"), {'retry_count': 3})
            <ErrorAction.SKIP: 'skip'>
            
            >>> handler.handle_error(AuthenticationError("无效"), {})
            <ErrorAction.ABORT: 'abort'>
        """
        context = context or {}
        retry_count = context.get('retry_count', 0)
        
        # 记录错误日志
        self._log_error(error, context)
        
        # 认证错误：中止任务，需要用户介入
        if isinstance(error, AuthenticationError):
            self.logger.error(
                "遇到认证错误，需要更新BDUSS凭证。任务将被中止。"
            )
            return ErrorAction.ABORT
        
        # 配置错误：中止任务，需要用户修正配置
        if isinstance(error, ConfigError):
            self.logger.error(
                "遇到配置错误，需要修正配置文件。任务将被中止。"
            )
            return ErrorAction.ABORT
        
        # 网络错误：如果未超过重试次数则重试，否则跳过
        if isinstance(error, NetworkError):
            if retry_count < self.max_retries:
                self.logger.warning(
                    f"网络错误，将进行第 {retry_count + 1} 次重试 "
                    f"(最多 {self.max_retries} 次)"
                )
                return ErrorAction.RETRY
            else:
                self.logger.error(
                    f"网络错误已重试 {retry_count} 次，达到上限。跳过此任务。"
                )
                return ErrorAction.SKIP
        
        # 反爬限制错误：总是重试（但会增加等待时间）
        if isinstance(error, RateLimitError):
            if retry_count < self.max_retries:
                self.logger.warning(
                    f"触发反爬限制，将延长等待时间后重试 "
                    f"(第 {retry_count + 1} 次，最多 {self.max_retries} 次)"
                )
                return ErrorAction.RETRY
            else:
                self.logger.error(
                    f"反爬限制错误已重试 {retry_count} 次，达到上限。跳过此任务。"
                )
                return ErrorAction.SKIP
        
        # 解析错误：不可重试，跳过
        if isinstance(error, ParseError):
            self.logger.error(
                "遇到数据解析错误，无法重试。跳过此任务。"
            )
            return ErrorAction.SKIP
        
        # 其他不可重试错误：跳过
        if isinstance(error, NonRetryableError):
            self.logger.error(
                f"遇到不可重试的错误: {type(error).__name__}。跳过此任务。"
            )
            return ErrorAction.SKIP
        
        # 其他可重试错误：如果未超过重试次数则重试
        if isinstance(error, RetryableError):
            if retry_count < self.max_retries:
                self.logger.warning(
                    f"可重试错误，将进行第 {retry_count + 1} 次重试"
                )
                return ErrorAction.RETRY
            else:
                self.logger.error(
                    f"可重试错误已重试 {retry_count} 次，达到上限。跳过此任务。"
                )
                return ErrorAction.SKIP
        
        # 未知错误：跳过
        self.logger.error(
            f"遇到未知错误类型: {type(error).__name__}。跳过此任务。"
        )
        return ErrorAction.SKIP
    
    def _log_error(self, error: Exception, context: dict) -> None:
        """记录错误日志
        
        Args:
            error: 异常对象
            context: 错误上下文信息
            
        需求：7.3, 7.4, 7.5
        """
        # 构建上下文信息字符串
        context_str = ""
        if context:
            parts = []
            if 'keyword' in context:
                parts.append(f"keyword={context['keyword']}")
            if 'city' in context:
                parts.append(f"city={context['city']}")
            if 'year' in context:
                parts.append(f"year={context['year']}")
            if 'retry_count' in context:
                parts.append(f"retry_count={context['retry_count']}")
            
            if parts:
                context_str = f" [{', '.join(parts)}]"
        
        # 记录错误
        error_type = type(error).__name__
        error_message = str(error)
        
        self.logger.error(
            f"错误类型: {error_type}, 错误信息: {error_message}{context_str}"
        )
    
    def format_error_message(
        self,
        error: Exception,
        context: Optional[dict] = None
    ) -> str:
        """格式化错误消息，用于向用户显示
        
        Args:
            error: 异常对象
            context: 错误上下文信息
            
        Returns:
            格式化的错误消息字符串
            
        需求：7.2
        
        Examples:
            >>> handler = ErrorHandler()
            >>> msg = handler.format_error_message(
            ...     AuthenticationError("BDUSS无效"),
            ...     {'keyword': '旅游', 'city': '广州'}
            ... )
            >>> "认证错误" in msg
            True
        """
        error_type = type(error).__name__
        error_message = str(error)
        
        # 根据错误类型提供友好的提示
        if isinstance(error, AuthenticationError):
            friendly_message = (
                "认证错误：BDUSS凭证无效或已过期。\n"
                "请重新登录百度账号并更新BDUSS凭证。"
            )
        elif isinstance(error, NetworkError):
            friendly_message = (
                "网络错误：无法连接到百度指数服务器。\n"
                "请检查网络连接，稍后重试。"
            )
        elif isinstance(error, RateLimitError):
            friendly_message = (
                "反爬限制：请求频率过高。\n"
                "系统将自动降低请求频率并重试。"
            )
        elif isinstance(error, ParseError):
            friendly_message = (
                "数据解析错误：无法解析服务器返回的数据。\n"
                "可能是API格式发生变化，请联系开发者。"
            )
        elif isinstance(error, ConfigError):
            friendly_message = (
                "配置错误：配置文件格式错误或参数无效。\n"
                "请检查配置文件并修正错误。"
            )
        else:
            friendly_message = f"{error_type}: {error_message}"
        
        # 添加上下文信息
        if context:
            context_parts = []
            if 'keyword' in context:
                context_parts.append(f"关键词: {context['keyword']}")
            if 'city' in context:
                context_parts.append(f"城市: {context['city']}")
            if 'year' in context:
                context_parts.append(f"年份: {context['year']}")
            
            if context_parts:
                friendly_message += f"\n\n任务信息：{', '.join(context_parts)}"
        
        return friendly_message
    
    def should_abort_batch(self, error: Exception) -> bool:
        """判断是否应该中止整个批量任务
        
        某些严重错误（如认证失败）应该立即中止所有任务，
        而不是继续处理后续任务。
        
        Args:
            error: 异常对象
            
        Returns:
            True 表示应该中止批量任务，False 表示可以继续
            
        需求：7.2
        
        Examples:
            >>> handler = ErrorHandler()
            >>> handler.should_abort_batch(AuthenticationError("无效"))
            True
            >>> handler.should_abort_batch(NetworkError("超时"))
            False
        """
        # 认证错误和配置错误应该中止批量任务
        return isinstance(error, (AuthenticationError, ConfigError))
