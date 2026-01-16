"""配置管理模块测试"""

import os
import tempfile
import pytest
import yaml
from src.config_manager import ConfigManager, ConfigError


class TestConfigManager:
    """ConfigManager类的单元测试"""
    
    def test_load_default_config_when_file_not_exists(self):
        """测试：配置文件不存在时使用默认配置"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "nonexistent.yaml")
            config = ConfigManager(config_file)
            
            # 验证默认值
            assert config.get('scraper.max_retries') == 3
            assert config.get('scraper.requests_per_minute') == 10
            assert config.get('data.default_format') == 'csv'
    
    def test_load_config_from_file(self):
        """测试：从文件加载配置"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test_config.yaml")
            
            # 创建测试配置文件
            test_config = {
                'scraper': {
                    'max_retries': 5,
                    'requests_per_minute': 20
                }
            }
            with open(config_file, 'w', encoding='utf-8') as f:
                yaml.safe_dump(test_config, f)
            
            config = ConfigManager(config_file)
            
            # 验证加载的值
            assert config.get('scraper.max_retries') == 5
            assert config.get('scraper.requests_per_minute') == 20
            # 验证默认值仍然存在
            assert config.get('scraper.timeout') == 30
    
    def test_get_with_default_value(self):
        """测试：获取不存在的配置项时返回默认值"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            assert config.get('nonexistent.key', 'default') == 'default'
            assert config.get('scraper.nonexistent', 100) == 100
    
    def test_set_config_value(self):
        """测试：设置配置项"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            config.set('scraper.max_retries', 10)
            assert config.get('scraper.max_retries') == 10
            
            config.set('auth.bduss', 'test_bduss')
            assert config.get('auth.bduss') == 'test_bduss'
    
    def test_save_config(self):
        """测试：保存配置到文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            config.set('scraper.max_retries', 7)
            config.save()
            
            # 重新加载验证
            config2 = ConfigManager(config_file)
            assert config2.get('scraper.max_retries') == 7
    
    def test_validate_invalid_requests_per_minute(self):
        """测试：验证无效的requests_per_minute"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            with pytest.raises(ConfigError, match="requests_per_minute 必须是正数"):
                config.set('scraper.requests_per_minute', -1)
    
    def test_validate_invalid_max_retries(self):
        """测试：验证无效的max_retries"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            with pytest.raises(ConfigError, match="max_retries 必须是非负整数"):
                config.set('scraper.max_retries', -1)
    
    def test_validate_invalid_format(self):
        """测试：验证无效的导出格式"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            with pytest.raises(ConfigError, match="default_format 必须是"):
                config.set('data.default_format', 'invalid_format')
    
    def test_validate_invalid_log_level(self):
        """测试：验证无效的日志级别"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            with pytest.raises(ConfigError, match="logging.level 必须是"):
                config.set('logging.level', 'INVALID')
    
    def test_validate_invalid_year(self):
        """测试：验证无效的年份"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            with pytest.raises(ConfigError, match="年份必须是2000-2100之间的整数"):
                config.set('defaults.years', [1999, 2020])
    
    def test_invalid_yaml_file(self):
        """测试：加载格式错误的YAML文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "invalid.yaml")
            
            # 创建格式错误的YAML文件
            with open(config_file, 'w') as f:
                f.write("invalid: yaml: content:\n  - broken")
            
            with pytest.raises(ConfigError, match="配置文件格式错误"):
                ConfigManager(config_file)
    
    def test_get_all_config(self):
        """测试：获取所有配置"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = os.path.join(tmpdir, "test.yaml")
            config = ConfigManager(config_file)
            
            all_config = config.get_all()
            assert isinstance(all_config, dict)
            assert 'scraper' in all_config
            assert 'auth' in all_config
            assert 'data' in all_config
