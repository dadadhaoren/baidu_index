"""数据存储模块

该模块负责数据的持久化和导出，包括：
- 保存爬取结果
- 导出为CSV、JSON、Excel格式
- 增量更新逻辑
- 元数据记录

需求：5.1, 5.2, 5.3, 5.4, 5.5
"""

import os
import json
import logging
import pandas as pd
from datetime import datetime
from typing import Optional, Dict, Any, List
from pathlib import Path
from dataclasses import dataclass, asdict


@dataclass
class IndexResult:
    """爬取结果数据模型"""
    keyword: str
    city: str
    province: str
    city_code: str
    year: int
    daily_average: float
    crawl_time: str
    status: str  # success, failed, partial
    error_message: Optional[str] = None


class DataStore:
    """数据存储模块
    
    负责数据的持久化和导出。支持CSV、JSON、Excel格式，
    实现增量更新逻辑，并记录元数据。
    
    需求：5.1, 5.2, 5.3, 5.4, 5.5
    """
    
    def __init__(self, output_dir: str = "./output"):
        """初始化数据存储
        
        Args:
            output_dir: 输出目录路径，默认为 "./output"
            
        需求：5.1
        """
        self.logger = logging.getLogger(__name__)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 内存中的数据存储
        self.results: List[IndexResult] = []
        
        # 元数据文件路径
        self.metadata_file = self.output_dir / "metadata.json"
        
        # 加载已有数据
        self._load_existing_data()
        self.logger.info(f"数据存储初始化完成，输出目录: {output_dir}")
    
    def _load_existing_data(self) -> None:
        """加载已有数据（用于增量更新）
        
        从输出目录加载已存在的数据文件。
        
        需求：5.4
        """
        # 尝试加载JSON格式的数据
        json_file = self.output_dir / "data.json"
        if json_file.exists():
            try:
                self.logger.info(f"加载已有数据: {json_file}")
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.results = [IndexResult(**item) for item in data]
                self.logger.info(f"成功加载 {len(self.results)} 条已有数据")
            except Exception as e:
                # 如果加载失败，从空开始
                self.logger.warning(f"加载已有数据失败: {e}，从空开始")
                self.results = []
        else:
            self.logger.debug("未找到已有数据文件")
            self.results = []
    
    def save_result(self, keyword: str, city: str, year: int,
                   daily_average: float, metadata: dict = None) -> None:
        """保存单条结果
        
        Args:
            keyword: 关键词
            city: 城市名称
            year: 年份
            daily_average: 日均值
            metadata: 额外的元数据（可选），包含province, city_code, status等
            
        需求：5.1, 5.4
        """
        if metadata is None:
            metadata = {}
        
        # 提取元数据
        province = metadata.get('province', '')
        city_code = metadata.get('city_code', '')
        status = metadata.get('status', 'success')
        error_message = metadata.get('error_message', None)
        
        # 创建结果对象
        result = IndexResult(
            keyword=keyword,
            city=city,
            province=province,
            city_code=city_code,
            year=year,
            daily_average=daily_average,
            crawl_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            status=status,
            error_message=error_message
        )
        
        # 增量更新逻辑：检查是否已存在相同的记录
        existing_index = self._find_existing_result(keyword, city, year)
        
        if existing_index is not None:
            # 更新已有记录
            self.logger.info(f"更新已有记录: keyword={keyword}, city={city}, year={year}")
            self.results[existing_index] = result
        else:
            # 添加新记录
            self.logger.info(f"添加新记录: keyword={keyword}, city={city}, year={year}, daily_average={daily_average}")
            self.results.append(result)
    
    def _find_existing_result(self, keyword: str, city: str, year: int) -> Optional[int]:
        """查找已存在的结果记录
        
        Args:
            keyword: 关键词
            city: 城市名称
            year: 年份
            
        Returns:
            如果找到，返回索引；否则返回None
            
        需求：5.4
        """
        for i, result in enumerate(self.results):
            if (result.keyword == keyword and 
                result.city == city and 
                result.year == year):
                return i
        return None
    
    def export_to_csv(self, filename: str = None) -> str:
        """导出为CSV文件
        
        Args:
            filename: 文件名，如果为None则使用默认名称
            
        Returns:
            导出文件的完整路径
            
        需求：5.2
        """
        if filename is None:
            filename = f"baidu_index_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        filepath = self.output_dir / filename
        
        self.logger.info(f"开始导出CSV文件: {filepath}")
        
        # 转换为DataFrame
        df = self._to_dataframe()
        
        # 导出为CSV
        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        
        # 更新元数据
        self._update_metadata('csv', str(filepath))
        
        self.logger.info(f"CSV文件导出成功: {filepath}，共 {len(df)} 条记录")
        
        return str(filepath)
    
    def export_to_json(self, filename: str = None) -> str:
        """导出为JSON文件
        
        Args:
            filename: 文件名，如果为None则使用默认名称
            
        Returns:
            导出文件的完整路径
            
        需求：5.2
        """
        if filename is None:
            filename = f"baidu_index_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        filepath = self.output_dir / filename
        
        self.logger.info(f"开始导出JSON文件: {filepath}")
        
        # 转换为字典列表
        data = [asdict(result) for result in self.results]
        
        # 导出为JSON
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        # 更新元数据
        self._update_metadata('json', str(filepath))
        
        self.logger.info(f"JSON文件导出成功: {filepath}，共 {len(data)} 条记录")
        
        return str(filepath)
    
    def export_to_excel(self, filename: str = None) -> str:
        """导出为Excel文件
        
        Args:
            filename: 文件名，如果为None则使用默认名称
            
        Returns:
            导出文件的完整路径
            
        需求：5.3
        """
        if filename is None:
            filename = f"baidu_index_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        filepath = self.output_dir / filename
        
        self.logger.info(f"开始导出Excel文件: {filepath}")
        
        # 转换为DataFrame
        df = self._to_dataframe()
        
        # 导出为Excel
        df.to_excel(filepath, index=False, engine='openpyxl')
        
        # 更新元数据
        self._update_metadata('excel', str(filepath))
        
        self.logger.info(f"Excel文件导出成功: {filepath}，共 {len(df)} 条记录")
        
        return str(filepath)
    
    def _to_dataframe(self) -> pd.DataFrame:
        """将结果转换为DataFrame
        
        Returns:
            包含所有结果的DataFrame
        """
        if not self.results:
            # 返回空DataFrame，但包含列名
            return pd.DataFrame(columns=[
                'keyword', 'city', 'province', 'city_code', 'year',
                'daily_average', 'crawl_time', 'status', 'error_message'
            ])
        
        data = [asdict(result) for result in self.results]
        return pd.DataFrame(data)
    
    def _update_metadata(self, format_type: str, filepath: str) -> None:
        """更新元数据记录
        
        Args:
            format_type: 导出格式类型
            filepath: 导出文件路径
            
        需求：5.5
        """
        metadata = {
            'last_export': {
                'format': format_type,
                'filepath': filepath,
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'record_count': len(self.results)
            }
        }
        
        # 如果元数据文件已存在，加载并更新
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    existing_metadata = json.load(f)
                
                # 添加到历史记录
                if 'export_history' not in existing_metadata:
                    existing_metadata['export_history'] = []
                
                existing_metadata['export_history'].append(metadata['last_export'])
                existing_metadata['last_export'] = metadata['last_export']
                
                metadata = existing_metadata
            except Exception:
                # 如果加载失败，使用新的元数据
                pass
        
        # 保存元数据
        with open(self.metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    def load_existing_data(self) -> pd.DataFrame:
        """加载已有数据（用于增量更新）
        
        Returns:
            包含已有数据的DataFrame
            
        需求：5.4
        """
        return self._to_dataframe()
    
    def get_results(self) -> List[IndexResult]:
        """获取所有结果
        
        Returns:
            结果列表
        """
        return self.results.copy()
    
    def clear_results(self) -> None:
        """清空所有结果"""
        self.results = []
    
    def get_result_count(self) -> int:
        """获取结果数量
        
        Returns:
            结果数量
        """
        return len(self.results)
    
    def get_metadata(self) -> Dict[str, Any]:
        """获取元数据
        
        Returns:
            元数据字典
            
        需求：5.5
        """
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}
