"""城市编码管理模块测试

包含单元测试和属性测试。
"""

import pytest
from hypothesis import given, strategies as st
from src.city_code_manager import CityCodeManager, CityCodeError


class TestCityCodeManagerProperties:
    """CityCodeManager的属性测试
    
    使用属性测试验证系统的正确性属性。
    """
    
    def test_city_name_to_code_bijection(self):
        """属性 2：城市名称到编码的双射性
        
        验证：需求 3.3
        
        对于任意有效的城市名称，转换为城市编码后再查询城市名称，
        应返回原始城市名称。
        
        Feature: baidu-index-scraper, Property 2: 城市名称到编码的双射性
        """
        manager = CityCodeManager()
        
        # 获取所有城市名称
        all_cities = manager.get_all_cities()
        city_names = [city['city'] for city in all_cities]
        
        # 使用Hypothesis生成策略测试所有城市
        @given(st.sampled_from(city_names))
        def check_bijection(city_name: str):
            # 城市名称 → 编码
            city_code = manager.get_city_code(city_name)
            
            # 编码 → 城市信息
            city_info = manager.get_city_by_code(city_code)
            
            # 验证往返一致性
            assert city_info is not None, f"编码 {city_code} 应该能找到对应的城市"
            assert city_info['city'] == city_name, \
                f"往返后的城市名称应该与原始名称一致: {city_name} != {city_info['city']}"
        
        # 执行测试
        check_bijection()


class TestCityCodeManagerUnit:
    """CityCodeManager的单元测试"""
    
    def test_get_city_code_success(self):
        """测试：成功获取城市编码"""
        manager = CityCodeManager()
        
        assert manager.get_city_code('广州') == '95'
        assert manager.get_city_code('深圳') == '94'
        assert manager.get_city_code('北京') == '11'
    
    def test_get_city_code_not_found(self):
        """测试：城市不存在时抛出异常"""
        manager = CityCodeManager()
        
        with pytest.raises(CityCodeError, match="未找到城市"):
            manager.get_city_code('不存在的城市')
    
    def test_get_city_code_empty_name(self):
        """测试：空城市名称抛出异常"""
        manager = CityCodeManager()
        
        with pytest.raises(CityCodeError, match="城市名称不能为空"):
            manager.get_city_code('')
    
    def test_get_city_by_code_success(self):
        """测试：成功根据编码获取城市信息"""
        manager = CityCodeManager()
        
        city_info = manager.get_city_by_code('95')
        assert city_info is not None
        assert city_info['city'] == '广州'
        assert city_info['province'] == '广东'
    
    def test_get_city_by_code_not_found(self):
        """测试：编码不存在时返回None"""
        manager = CityCodeManager()
        
        city_info = manager.get_city_by_code('99999')
        assert city_info is None
    
    def test_get_cities_by_province_success(self):
        """测试：成功获取省份的所有城市"""
        manager = CityCodeManager()
        
        cities = manager.get_cities_by_province('广东')
        assert len(cities) == 21  # 广东省有21个城市
        city_names = [city['city'] for city in cities]
        assert '广州' in city_names
        assert '深圳' in city_names
    
    def test_get_cities_by_province_not_found(self):
        """测试：省份不存在时抛出异常"""
        manager = CityCodeManager()
        
        with pytest.raises(CityCodeError, match="未找到省份"):
            manager.get_cities_by_province('不存在的省份')
    
    def test_get_cities_by_province_empty_name(self):
        """测试：空省份名称抛出异常"""
        manager = CityCodeManager()
        
        with pytest.raises(CityCodeError, match="省份名称不能为空"):
            manager.get_cities_by_province('')
    
    def test_search_city_by_name(self):
        """测试：按城市名称模糊搜索"""
        manager = CityCodeManager()
        
        results = manager.search_city('州')
        city_names = [city['city'] for city in results]
        assert '广州' in city_names
        assert '福州' in city_names
        assert '杭州' in city_names
    
    def test_search_city_by_province(self):
        """测试：按省份名称模糊搜索"""
        manager = CityCodeManager()
        
        results = manager.search_city('广东')
        assert len(results) == 21  # 广东省有21个城市
        for city in results:
            assert city['province'] == '广东'
    
    def test_search_city_empty_keyword(self):
        """测试：空关键词返回空列表"""
        manager = CityCodeManager()
        
        results = manager.search_city('')
        assert results == []
    
    def test_city_exists(self):
        """测试：检查城市是否存在"""
        manager = CityCodeManager()
        
        assert manager.city_exists('广州') is True
        assert manager.city_exists('不存在的城市') is False
    
    def test_province_exists(self):
        """测试：检查省份是否存在"""
        manager = CityCodeManager()
        
        assert manager.province_exists('广东') is True
        assert manager.province_exists('不存在的省份') is False
    
    def test_get_all_cities(self):
        """测试：获取所有城市"""
        manager = CityCodeManager()
        
        cities = manager.get_all_cities()
        assert len(cities) == 362
        assert isinstance(cities, list)
    
    def test_get_all_provinces(self):
        """测试：获取所有省份"""
        manager = CityCodeManager()
        
        provinces = manager.get_all_provinces()
        assert '广东' in provinces
        assert '浙江' in provinces
        assert '江苏' in provinces
    
    def test_get_city_count(self):
        """测试：获取城市总数"""
        manager = CityCodeManager()
        
        assert manager.get_city_count() == 362
    
    def test_get_province_count(self):
        """测试：获取省份总数"""
        manager = CityCodeManager()
        
        province_count = manager.get_province_count()
        assert province_count > 0
