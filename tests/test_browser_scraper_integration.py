"""BrowserScraper集成测试

集成测试验证基于浏览器的爬虫引擎的完整工作流程，包括：
- 单次查询（需要有效Cookie）
- 批量查询
- 错误处理

需求：2.1, 2.2, 3.1

注意：
- 这些测试需要有效的Cookie才能运行
- 测试使用较低的请求频率以避免触发反爬限制
- 建议使用少量测试数据
"""

import pytest
import os
import time
from typing import Optional

from src.browser_scraper import BrowserScraper
from src.city_code_manager import CityCodeManager, CityCodeError
from src.error_handler import AuthenticationError, ScraperError


# 跳过集成测试的标记
pytestmark = pytest.mark.integration


class TestBrowserScraperIntegration:
    """BrowserScraper集成测试
    
    需要有效Cookie才能运行
    """
    
    @pytest.fixture(scope="class")
    def scraper(self):
        """创建BrowserScraper实例
        
        使用class scope以复用浏览器实例，减少启动开销
        """
        # 检查凭证文件是否存在
        if not os.path.exists("credentials.yaml"):
            pytest.skip("credentials.yaml 文件不存在")
        
        # 创建爬虫实例，使用较长的请求延迟
        scraper = BrowserScraper(
            config_path="config.yaml",
            credentials_path="credentials.yaml",
            headless=True  # 无头模式
        )
        # 设置较长的请求延迟以避免反爬
        scraper.request_delay = 5
        
        yield scraper
        
        # 清理：关闭浏览器
        scraper.close()
    
    def test_validate_credentials(self, scraper):
        """测试凭证验证
        
        验证Cookie是否有效
        
        需求：1.1, 1.2
        """
        is_valid = scraper.validate_credentials()
        
        if not is_valid:
            pytest.skip("Cookie无效或已过期，请更新credentials.yaml")
        
        assert is_valid, "凭证验证应该成功"
        print("✓ 凭证验证通过")
    
    def test_single_query_nationwide(self, scraper):
        """测试单次查询 - 全国数据
        
        验证能够获取全国范围的年度日均值
        
        需求：2.1, 2.2
        """
        # 先验证凭证
        if not scraper.validate_credentials():
            pytest.skip("Cookie无效，跳过测试")
        
        keyword = "旅游"
        city_code = "0"  # 全国
        year = 2024
        
        try:
            daily_average = scraper.fetch_annual_average(keyword, city_code, year)
            
            # 验证结果
            assert daily_average is not None, "日均值不应为空"
            assert isinstance(daily_average, (int, float)), "日均值应为数值类型"
            assert daily_average >= 0, "日均值应为非负数"
            
            print(f"✓ 单次查询成功: {keyword} 全国 {year}年 日均值={daily_average}")
            
        except AuthenticationError as e:
            pytest.fail(f"认证失败: {e}")
        except ScraperError as e:
            pytest.fail(f"爬取失败: {e}")
    
    def test_single_query_by_city_name(self, scraper):
        """测试单次查询 - 按城市名称
        
        验证能够根据城市名称获取数据
        
        需求：2.1, 3.1
        """
        # 先验证凭证
        if not scraper.validate_credentials():
            pytest.skip("Cookie无效，跳过测试")
        
        keyword = "旅游"
        city_name = "广州"
        year = 2024
        
        try:
            result = scraper.fetch_by_city_name(keyword, city_name, year)
            
            # 验证结果结构
            assert result is not None, "结果不应为空"
            assert result['keyword'] == keyword, "关键词应匹配"
            assert result['city'] == city_name, "城市应匹配"
            assert result['year'] == year, "年份应匹配"
            assert result['city_code'] == "95", "广州的城市编码应为95"
            assert result['province'] == "广东", "广州的省份应为广东"
            
            # 验证数据
            assert result['daily_average'] is not None, "日均值不应为空"
            assert isinstance(result['daily_average'], (int, float)), "日均值应为数值类型"
            assert result['daily_average'] >= 0, "日均值应为非负数"
            
            print(f"✓ 按城市名称查询成功: {keyword} {city_name} {year}年 日均值={result['daily_average']}")
            
        except CityCodeError as e:
            pytest.fail(f"城市编码错误: {e}")
        except AuthenticationError as e:
            pytest.fail(f"认证失败: {e}")
        except ScraperError as e:
            pytest.fail(f"爬取失败: {e}")
    
    def test_batch_query_multiple_years(self, scraper):
        """测试批量查询 - 多年份
        
        验证能够批量获取多个年份的数据
        
        需求：2.1, 4.1
        """
        # 先验证凭证
        if not scraper.validate_credentials():
            pytest.skip("Cookie无效，跳过测试")
        
        keyword = "旅游"
        city_code = "0"  # 全国
        years = [2023, 2024]  # 只测试2个年份，减少请求
        
        try:
            results = scraper.fetch_multiple_years(keyword, city_code, years)
            
            # 验证结果数量
            assert len(results) == len(years), f"结果数量应为{len(years)}"
            
            # 验证每个结果
            success_count = 0
            for i, result in enumerate(results):
                assert result['keyword'] == keyword, "关键词应匹配"
                assert result['year'] == years[i], "年份应匹配"
                
                if 'error' not in result:
                    success_count += 1
                    assert result['daily_average'] is not None, "日均值不应为空"
                    assert result['daily_average'] >= 0, "日均值应为非负数"
                    print(f"  - {years[i]}年: 日均值={result['daily_average']}")
            
            print(f"✓ 多年份查询成功: {success_count}/{len(years)} 个年份")
            
        except Exception as e:
            pytest.fail(f"批量查询失败: {e}")
    
    def test_error_handling_invalid_city(self, scraper):
        """测试错误处理 - 无效城市
        
        验证系统能够正确处理无效的城市名称
        
        需求：3.1
        """
        keyword = "旅游"
        invalid_city = "不存在的城市ABC123"
        year = 2024
        
        # 应该抛出CityCodeError
        with pytest.raises(CityCodeError):
            scraper.fetch_by_city_name(keyword, invalid_city, year)
        
        print("✓ 无效城市错误处理正确")


class TestBrowserScraperOffline:
    """BrowserScraper离线测试
    
    不需要网络请求的功能测试
    """
    
    @pytest.fixture
    def city_manager(self):
        """创建CityCodeManager实例"""
        return CityCodeManager()
    
    def test_city_code_lookup(self, city_manager):
        """测试城市编码查询
        
        需求：3.2, 3.3
        """
        # 测试已知城市
        assert city_manager.get_city_code("广州") == "95"
        assert city_manager.get_city_code("深圳") == "94"
        assert city_manager.get_city_code("北京") == "11"
        assert city_manager.get_city_code("上海") == "12"
        
        print("✓ 城市编码查询正确")
    
    def test_city_search(self, city_manager):
        """测试城市搜索
        
        需求：3.5
        """
        # 搜索包含"州"的城市
        results = city_manager.search_city("州")
        assert len(results) > 0, "应该能搜索到城市"
        
        city_names = [r['city'] for r in results]
        assert "广州" in city_names, "应该包含广州"
        
        print(f"✓ 城市搜索正确: 找到 {len(results)} 个包含'州'的城市")
    
    def test_province_query(self, city_manager):
        """测试省份查询
        
        需求：3.5
        """
        # 获取所有省份
        provinces = city_manager.get_all_provinces()
        assert len(provinces) > 0, "应该有省份"
        assert "广东" in provinces, "应该包含广东"
        
        # 获取广东的城市
        cities = city_manager.get_cities_by_province("广东")
        assert len(cities) > 0, "广东应该有城市"
        
        city_names = [c['city'] for c in cities]
        assert "广州" in city_names, "广东应该包含广州"
        assert "深圳" in city_names, "广东应该包含深圳"
        
        print(f"✓ 省份查询正确: 广东有 {len(cities)} 个城市")
    
    def test_url_building(self):
        """测试URL构建
        
        需求：2.1
        """
        scraper = BrowserScraper.__new__(BrowserScraper)
        scraper.logger = __import__('logging').getLogger(__name__)
        
        # 测试基本URL
        url = scraper._build_trend_url("旅游")
        assert "index.baidu.com" in url
        assert "旅游" in url or "%E6%97%85%E6%B8%B8" in url  # URL编码
        
        # 测试带地区的URL
        url = scraper._build_trend_url("旅游", area="95")
        assert "area=95" in url
        
        # 测试带日期的URL（日期格式为YYYYMMDD）
        url = scraper._build_trend_url("旅游", area="0", start_date="2024-01-01", end_date="2024-12-31")
        assert "startDate=20240101" in url
        assert "endDate=20241231" in url
        
        print("✓ URL构建正确")


if __name__ == "__main__":
    # 运行集成测试
    # pytest tests/test_browser_scraper_integration.py -v -s -m integration
    pytest.main([__file__, "-v", "-s"])
