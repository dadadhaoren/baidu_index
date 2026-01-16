"""配置管理模块

该模块负责管理系统配置，包括：
- 从YAML文件加载配置
- 提供配置项的获取和设置
- 处理默认值
- 验证配置有效性

需求：8.1, 8.2, 8.3, 8.4, 8.5
"""

import os
import yaml
import logging
from typing import Any, Optional, Dict
from pathlib import Path

from src.error_handler import ConfigError


class ConfigManager:
    """配置管理器
    
    负责加载、验证和管理系统配置。支持从YAML文件读取配置，
    提供配置项的获取和设置方法，并处理默认值。
    """
    
    # 默认配置
    DEFAULT_CONFIG = {
        'auth': {
            'bduss': ''
        },
        'scraper': {
            'requests_per_minute': 10,
            'max_retries': 3,
            'backoff_factor': 2.0,
            'timeout': 30
        },
        'data': {
            'output_dir': './output',
            'default_format': 'csv'
        },
        'logging': {
            'level': 'INFO',
            'file': './logs/scraper.log'
        },
        'defaults': {
            'years': [2020, 2021, 2022, 2023],
            'cities': []
        }
    }
    
    def __init__(self, config_file: str = "config.yaml"):
        """初始化配置管理器
        
        Args:
            config_file: 配置文件路径，默认为 "config.yaml"
            
        Raises:
            ConfigError: 配置文件格式错误或验证失败
        """
        self.logger = logging.getLogger(__name__)
        self.config_file = config_file
        self.config: Dict[str, Any] = {}
        self._load_config()
        self._validate_config()
        self.logger.info(f"配置管理器初始化完成，配置文件: {config_file}")
    
    def _load_config(self) -> None:
        """从文件加载配置
        
        如果配置文件不存在，使用默认配置。
        如果配置文件存在但格式错误，抛出ConfigError。
        
        需求：8.1, 8.3
        """
        if not os.path.exists(self.config_file):
            # 配置文件不存在，使用默认值
            self.logger.warning(f"配置文件不存在: {self.config_file}，使用默认配置")
            self.config = self._deep_copy_dict(self.DEFAULT_CONFIG)
            return
        
        self.logger.info(f"开始加载配置文件: {self.config_file}")
        
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                loaded_config = yaml.safe_load(f)
                
            if loaded_config is None:
                # 空文件，使用默认配置
                self.logger.warning("配置文件为空，使用默认配置")
                self.config = self._deep_copy_dict(self.DEFAULT_CONFIG)
            else:
                # 合并加载的配置和默认配置
                self.config = self._merge_with_defaults(loaded_config)
                self.logger.info("配置文件加载成功")
                
        except yaml.YAMLError as e:
            self.logger.error(f"配置文件格式错误: {e}")
            raise ConfigError(f"配置文件格式错误: {e}")
        except Exception as e:
            self.logger.error(f"加载配置文件失败: {e}")
            raise ConfigError(f"加载配置文件失败: {e}")
    
    def _merge_with_defaults(self, loaded_config: Dict[str, Any]) -> Dict[str, Any]:
        """将加载的配置与默认配置合并
        
        Args:
            loaded_config: 从文件加载的配置
            
        Returns:
            合并后的配置字典
            
        需求：8.3
        """
        merged = self._deep_copy_dict(self.DEFAULT_CONFIG)
        self._deep_merge(merged, loaded_config)
        return merged
    
    def _deep_merge(self, base: Dict[str, Any], override: Dict[str, Any]) -> None:
        """深度合并两个字典
        
        Args:
            base: 基础字典（会被修改）
            override: 覆盖字典
        """
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value
    
    def _deep_copy_dict(self, d: Dict[str, Any]) -> Dict[str, Any]:
        """深度复制字典
        
        Args:
            d: 要复制的字典
            
        Returns:
            复制后的字典
        """
        result = {}
        for key, value in d.items():
            if isinstance(value, dict):
                result[key] = self._deep_copy_dict(value)
            elif isinstance(value, list):
                result[key] = value.copy()
            else:
                result[key] = value
        return result
    
    def _validate_config(self) -> None:
        """验证配置有效性
        
        检查配置项的类型和值是否合法。
        
        Raises:
            ConfigError: 配置验证失败
            
        需求：8.4, 8.5
        """
        # 验证 scraper 配置
        if 'scraper' in self.config:
            scraper = self.config['scraper']
            
            # 验证 requests_per_minute
            rpm = scraper.get('requests_per_minute')
            if not isinstance(rpm, (int, float)) or rpm <= 0:
                raise ConfigError(
                    f"scraper.requests_per_minute 必须是正数，当前值: {rpm}"
                )
            
            # 验证 max_retries
            max_retries = scraper.get('max_retries')
            if not isinstance(max_retries, int) or max_retries < 0:
                raise ConfigError(
                    f"scraper.max_retries 必须是非负整数，当前值: {max_retries}"
                )
            
            # 验证 backoff_factor
            backoff = scraper.get('backoff_factor')
            if not isinstance(backoff, (int, float)) or backoff < 1:
                raise ConfigError(
                    f"scraper.backoff_factor 必须大于等于1，当前值: {backoff}"
                )
            
            # 验证 timeout
            timeout = scraper.get('timeout')
            if not isinstance(timeout, (int, float)) or timeout <= 0:
                raise ConfigError(
                    f"scraper.timeout 必须是正数，当前值: {timeout}"
                )
        
        # 验证 data 配置
        if 'data' in self.config:
            data = self.config['data']
            
            # 验证 default_format
            format_val = data.get('default_format')
            valid_formats = ['csv', 'json', 'excel']
            if format_val not in valid_formats:
                raise ConfigError(
                    f"data.default_format 必须是 {valid_formats} 之一，当前值: {format_val}"
                )
        
        # 验证 logging 配置
        if 'logging' in self.config:
            logging = self.config['logging']
            
            # 验证 level
            level = logging.get('level')
            valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR']
            if level not in valid_levels:
                raise ConfigError(
                    f"logging.level 必须是 {valid_levels} 之一，当前值: {level}"
                )
        
        # 验证 defaults 配置
        if 'defaults' in self.config:
            defaults = self.config['defaults']
            
            # 验证 years
            years = defaults.get('years')
            if not isinstance(years, list):
                raise ConfigError(
                    f"defaults.years 必须是列表，当前类型: {type(years)}"
                )
            
            for year in years:
                if not isinstance(year, int) or year < 2000 or year > 2100:
                    raise ConfigError(
                        f"defaults.years 中的年份必须是2000-2100之间的整数，当前值: {year}"
                    )
            
            # 验证 cities
            cities = defaults.get('cities')
            if not isinstance(cities, list):
                raise ConfigError(
                    f"defaults.cities 必须是列表，当前类型: {type(cities)}"
                )
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项
        
        支持使用点号分隔的键路径，如 "scraper.max_retries"
        
        Args:
            key: 配置项键，支持点号分隔的路径
            default: 默认值，当键不存在时返回
            
        Returns:
            配置项的值，如果不存在则返回默认值
            
        需求：8.2
        
        Examples:
            >>> config.get('scraper.max_retries')
            3
            >>> config.get('scraper.timeout', 30)
            30
        """
        keys = key.split('.')
        value = self.config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any) -> None:
        """设置配置项
        
        支持使用点号分隔的键路径，如 "scraper.max_retries"
        设置后会自动验证配置的有效性。
        
        Args:
            key: 配置项键，支持点号分隔的路径
            value: 要设置的值
            
        Raises:
            ConfigError: 设置的值导致配置验证失败
            
        需求：8.2, 8.4
        
        Examples:
            >>> config.set('scraper.max_retries', 5)
            >>> config.set('auth.bduss', 'your_bduss_here')
        """
        keys = key.split('.')
        target = self.config
        
        # 导航到目标位置
        for k in keys[:-1]:
            if k not in target:
                target[k] = {}
            target = target[k]
        
        # 设置值
        target[keys[-1]] = value
        
        # 验证配置
        self._validate_config()
    
    def save(self) -> None:
        """保存配置到文件
        
        将当前配置保存到配置文件中。
        
        Raises:
            ConfigError: 保存失败
            
        需求：8.1
        """
        self.logger.info(f"开始保存配置到文件: {self.config_file}")
        
        try:
            # 确保目录存在
            config_dir = os.path.dirname(self.config_file)
            if config_dir and not os.path.exists(config_dir):
                os.makedirs(config_dir)
            
            with open(self.config_file, 'w', encoding='utf-8') as f:
                yaml.safe_dump(
                    self.config,
                    f,
                    default_flow_style=False,
                    allow_unicode=True,
                    sort_keys=False
                )
            
            self.logger.info("配置文件保存成功")
        except Exception as e:
            self.logger.error(f"保存配置文件失败: {e}")
            raise ConfigError(f"保存配置文件失败: {e}")
    
    def get_all(self) -> Dict[str, Any]:
        """获取所有配置
        
        Returns:
            完整的配置字典
        """
        return self._deep_copy_dict(self.config)
