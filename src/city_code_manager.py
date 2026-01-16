"""城市编码管理模块

该模块负责管理城市名称与百度指数城市编码的映射关系，包括：
- 加载城市编码数据
- 城市名称到编码的转换
- 按省份查询城市
- 城市模糊搜索

需求：3.2, 3.3, 3.5
"""

import json
import os
import logging
from typing import List, Dict, Optional
from pathlib import Path

from src.error_handler import CityCodeError


class CityCodeManager:
    """城市编码管理器
    
    负责管理城市名称与百度指数城市编码的映射关系。
    提供城市查询、编码转换和模糊搜索功能。
    """
    
    # 默认城市编码数据文件路径
    DEFAULT_DATA_FILE = "data/city_codes.json"
    
    def __init__(self, data_file: str = None):
        """初始化城市编码管理器
        
        Args:
            data_file: 城市编码数据文件路径，默认为 "data/city_codes.json"
            
        Raises:
            CityCodeError: 数据文件不存在或格式错误
            
        需求：3.2
        """
        self.logger = logging.getLogger(__name__)
        self.data_file = data_file or self.DEFAULT_DATA_FILE
        self.cities: List[Dict[str, str]] = []
        self._city_name_to_code: Dict[str, str] = {}
        self._province_to_cities: Dict[str, List[Dict[str, str]]] = {}
        
        self._load_city_data()
        self._build_indexes()
        self.logger.info(f"城市编码管理器初始化完成，加载了 {len(self.cities)} 个城市")
    
    def _load_city_data(self) -> None:
        """从文件加载城市编码数据
        
        Raises:
            CityCodeError: 数据文件不存在或格式错误
            
        需求：3.2
        """
        if not os.path.exists(self.data_file):
            self.logger.error(f"城市编码数据文件不存在: {self.data_file}")
            raise CityCodeError(f"城市编码数据文件不存在: {self.data_file}")
        
        self.logger.info(f"开始加载城市编码数据: {self.data_file}")
        
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                self.cities = json.load(f)
            
            if not isinstance(self.cities, list):
                self.logger.error("城市编码数据格式错误：应为列表")
                raise CityCodeError("城市编码数据格式错误：应为列表")
            
            # 验证数据格式
            for city in self.cities:
                if not isinstance(city, dict):
                    self.logger.error("城市编码数据格式错误：列表项应为字典")
                    raise CityCodeError("城市编码数据格式错误：列表项应为字典")
                
                required_fields = ['province', 'city', 'code']
                for field in required_fields:
                    if field not in city:
                        self.logger.error(f"城市编码数据格式错误：缺少必需字段 '{field}'")
                        raise CityCodeError(
                            f"城市编码数据格式错误：缺少必需字段 '{field}'"
                        )
            
            self.logger.info(f"成功加载 {len(self.cities)} 个城市数据")
                        
        except json.JSONDecodeError as e:
            self.logger.error(f"城市编码数据文件JSON格式错误: {e}")
            raise CityCodeError(f"城市编码数据文件JSON格式错误: {e}")
        except Exception as e:
            self.logger.error(f"加载城市编码数据失败: {e}")
            raise CityCodeError(f"加载城市编码数据失败: {e}")
    
    def _build_indexes(self) -> None:
        """构建索引以加速查询
        
        构建城市名称到编码的映射和省份到城市列表的映射。
        """
        self._city_name_to_code = {}
        self._province_to_cities = {}
        
        for city_data in self.cities:
            city_name = city_data['city']
            city_code = city_data['code']
            province = city_data['province']
            
            # 构建城市名称到编码的映射
            self._city_name_to_code[city_name] = city_code
            
            # 构建省份到城市列表的映射
            if province not in self._province_to_cities:
                self._province_to_cities[province] = []
            self._province_to_cities[province].append(city_data)
    
    def get_city_code(self, city_name: str) -> str:
        """根据城市名称获取城市编码
        
        Args:
            city_name: 城市名称，如 "广州"、"深圳"
            
        Returns:
            城市编码字符串
            
        Raises:
            CityCodeError: 城市名称不存在
            
        需求：3.3
        
        Examples:
            >>> manager.get_city_code('广州')
            '95'
            >>> manager.get_city_code('深圳')
            '94'
        """
        if not city_name:
            self.logger.error("城市名称不能为空")
            raise CityCodeError("城市名称不能为空")
        
        city_code = self._city_name_to_code.get(city_name)
        
        if city_code is None:
            self.logger.warning(f"未找到城市: {city_name}")
            raise CityCodeError(f"未找到城市: {city_name}")
        
        self.logger.debug(f"获取城市编码: {city_name} -> {city_code}")
        return city_code
    
    def get_city_by_code(self, city_code: str) -> Optional[Dict[str, str]]:
        """根据城市编码获取城市信息
        
        Args:
            city_code: 城市编码
            
        Returns:
            城市信息字典，如果未找到则返回 None
            
        需求：3.3
        """
        for city_data in self.cities:
            if city_data['code'] == city_code:
                return city_data.copy()
        
        return None
    
    def get_cities_by_province(self, province_name: str) -> List[Dict[str, str]]:
        """获取指定省份的所有城市
        
        Args:
            province_name: 省份名称，如 "广东"、"浙江"
            
        Returns:
            城市信息列表，每个元素为包含 province、city、code 的字典
            
        Raises:
            CityCodeError: 省份名称不存在
            
        需求：3.5
        
        Examples:
            >>> manager.get_cities_by_province('广东')
            [
                {'province': '广东', 'city': '广州', 'code': '95'},
                {'province': '广东', 'city': '深圳', 'code': '94'},
                ...
            ]
        """
        if not province_name:
            raise CityCodeError("省份名称不能为空")
        
        cities = self._province_to_cities.get(province_name)
        
        if cities is None:
            raise CityCodeError(f"未找到省份: {province_name}")
        
        # 返回副本以防止外部修改
        return [city.copy() for city in cities]
    
    def get_all_cities(self) -> List[Dict[str, str]]:
        """获取所有城市列表
        
        Returns:
            所有城市信息列表
            
        需求：3.2
        """
        return [city.copy() for city in self.cities]
    
    def get_all_provinces(self) -> List[str]:
        """获取所有省份列表
        
        Returns:
            所有省份名称列表
        """
        return list(self._province_to_cities.keys())
    
    def search_city(self, keyword: str) -> List[Dict[str, str]]:
        """模糊搜索城市
        
        根据关键词搜索城市名称或省份名称中包含该关键词的所有城市。
        
        Args:
            keyword: 搜索关键词
            
        Returns:
            匹配的城市信息列表
            
        需求：3.2
        
        Examples:
            >>> manager.search_city('州')
            [
                {'province': '广东', 'city': '广州', 'code': '95'},
                {'province': '福建', 'city': '福州', 'code': '200'},
                ...
            ]
        """
        if not keyword:
            return []
        
        results = []
        keyword_lower = keyword.lower()
        
        for city_data in self.cities:
            city_name = city_data['city'].lower()
            province_name = city_data['province'].lower()
            
            # 检查城市名称或省份名称是否包含关键词
            if keyword_lower in city_name or keyword_lower in province_name:
                results.append(city_data.copy())
        
        return results
    
    def city_exists(self, city_name: str) -> bool:
        """检查城市是否存在
        
        Args:
            city_name: 城市名称
            
        Returns:
            True 如果城市存在，False 否则
        """
        return city_name in self._city_name_to_code
    
    def province_exists(self, province_name: str) -> bool:
        """检查省份是否存在
        
        Args:
            province_name: 省份名称
            
        Returns:
            True 如果省份存在，False 否则
        """
        return province_name in self._province_to_cities
    
    def get_city_count(self) -> int:
        """获取城市总数
        
        Returns:
            城市总数
        """
        return len(self.cities)
    
    def get_province_count(self) -> int:
        """获取省份总数
        
        Returns:
            省份总数
        """
        return len(self._province_to_cities)
