"""数据存储模块测试

包含单元测试和属性测试。
"""

import pytest
import json
import pandas as pd
import tempfile
import shutil
from pathlib import Path
from hypothesis import given, strategies as st, settings
from src.data_store import DataStore, IndexResult


# 定义Hypothesis策略
# 定义需要过滤的关键词（这些值在CSV/Excel中会被误解析）
PROBLEMATIC_KEYWORDS = {'null', 'NULL', 'Null', 'nan', 'NaN', 'NAN', 'na', 'NA', 'N/A', 'n/a',
                        'true', 'TRUE', 'True', 'false', 'FALSE', 'False', 'none', 'None', 'NONE'}


def is_valid_keyword(keyword: str) -> bool:
    """检查关键词是否有效（不会被CSV/Excel误解析）"""
    if not keyword or keyword.isspace():
        return False
    # 过滤掉会被解析为特殊值的关键词
    if keyword.lower() in {k.lower() for k in PROBLEMATIC_KEYWORDS}:
        return False
    # 过滤掉纯数字字符串（Excel会将"00"转换为0）
    if keyword.isdigit():
        return False
    # 过滤掉以0开头的数字字符串
    if keyword and keyword[0] == '0' and len(keyword) > 1 and keyword[1:].isdigit():
        return False
    return True


@st.composite
def index_result_strategy(draw):
    """生成随机的IndexResult数据"""
    # 使用简单的文本策略，包含中文和英文字符
    # 过滤掉会被CSV/Excel误解析的值
    keyword = draw(st.one_of(
        st.text(min_size=1, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789').filter(is_valid_keyword),
        st.sampled_from(['旅游', '美食', '购物', '酒店', '景点', '交通', '天气', '新闻'])
    ))
    city = draw(st.sampled_from(['广州', '深圳', '北京', '上海', '杭州', '成都']))
    province = draw(st.sampled_from(['广东', '北京', '上海', '浙江', '四川']))
    city_code = draw(st.text(min_size=1, max_size=5, alphabet='0123456789'))
    year = draw(st.integers(min_value=2011, max_value=2024))
    daily_average = draw(st.floats(min_value=0.0, max_value=1000000.0, allow_nan=False, allow_infinity=False))
    status = draw(st.sampled_from(['success', 'failed', 'partial']))
    
    return {
        'keyword': keyword,
        'city': city,
        'province': province,
        'city_code': city_code,
        'year': year,
        'daily_average': daily_average,
        'status': status
    }


class TestDataStoreUnitTests:
    """DataStore的单元测试
    
    测试数据保存、加载、导出和增量更新功能。
    需求：5.1, 5.2, 5.3, 5.4
    """
    
    def test_save_and_load_single_result(self):
        """测试保存和加载单条结果
        
        需求：5.1
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 保存单条结果
            store.save_result(
                keyword='旅游',
                city='广州',
                year=2023,
                daily_average=12345.67,
                metadata={
                    'province': '广东',
                    'city_code': '95',
                    'status': 'success'
                }
            )
            
            # 验证结果已保存
            results = store.get_results()
            assert len(results) == 1
            
            result = results[0]
            assert result.keyword == '旅游'
            assert result.city == '广州'
            assert result.year == 2023
            assert abs(result.daily_average - 12345.67) < 0.01
            assert result.province == '广东'
            assert result.city_code == '95'
            assert result.status == 'success'
    
    def test_save_multiple_results(self):
        """测试保存多条结果
        
        需求：5.1
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 保存多条结果
            test_data = [
                ('旅游', '广州', 2023, 12345.67),
                ('美食', '深圳', 2022, 23456.78),
                ('购物', '北京', 2021, 34567.89)
            ]
            
            for keyword, city, year, avg in test_data:
                store.save_result(
                    keyword=keyword,
                    city=city,
                    year=year,
                    daily_average=avg,
                    metadata={'province': '测试省', 'city_code': '99', 'status': 'success'}
                )
            
            # 验证所有结果已保存
            results = store.get_results()
            assert len(results) == 3
            
            # 验证每条数据
            for i, (keyword, city, year, avg) in enumerate(test_data):
                assert results[i].keyword == keyword
                assert results[i].city == city
                assert results[i].year == year
                assert abs(results[i].daily_average - avg) < 0.01
    
    def test_export_to_csv(self):
        """测试CSV格式导出
        
        需求：5.2
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 添加测试数据
            store.save_result(
                keyword='测试关键词',
                city='测试城市',
                year=2023,
                daily_average=1000.0,
                metadata={'province': '测试省', 'city_code': '100', 'status': 'success'}
            )
            
            # 导出为CSV
            csv_path = store.export_to_csv('test.csv')
            
            # 验证文件存在
            assert Path(csv_path).exists()
            
            # 读取CSV并验证内容
            df = pd.read_csv(csv_path)
            assert len(df) == 1
            assert df.iloc[0]['keyword'] == '测试关键词'
            assert df.iloc[0]['city'] == '测试城市'
            assert df.iloc[0]['year'] == 2023
            assert abs(df.iloc[0]['daily_average'] - 1000.0) < 0.01
    
    def test_export_to_json(self):
        """测试JSON格式导出
        
        需求：5.2
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 添加测试数据
            store.save_result(
                keyword='测试关键词',
                city='测试城市',
                year=2023,
                daily_average=2000.0,
                metadata={'province': '测试省', 'city_code': '100', 'status': 'success'}
            )
            
            # 导出为JSON
            json_path = store.export_to_json('test.json')
            
            # 验证文件存在
            assert Path(json_path).exists()
            
            # 读取JSON并验证内容
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            assert len(data) == 1
            assert data[0]['keyword'] == '测试关键词'
            assert data[0]['city'] == '测试城市'
            assert data[0]['year'] == 2023
            assert abs(data[0]['daily_average'] - 2000.0) < 0.01
    
    def test_export_to_excel(self):
        """测试Excel格式导出
        
        需求：5.3
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 添加测试数据
            store.save_result(
                keyword='测试关键词',
                city='测试城市',
                year=2023,
                daily_average=3000.0,
                metadata={'province': '测试省', 'city_code': '100', 'status': 'success'}
            )
            
            # 导出为Excel
            excel_path = store.export_to_excel('test.xlsx')
            
            # 验证文件存在
            assert Path(excel_path).exists()
            
            # 读取Excel并验证内容
            df = pd.read_excel(excel_path, engine='openpyxl')
            assert len(df) == 1
            assert df.iloc[0]['keyword'] == '测试关键词'
            assert df.iloc[0]['city'] == '测试城市'
            assert df.iloc[0]['year'] == 2023
            assert abs(df.iloc[0]['daily_average'] - 3000.0) < 0.01
    
    def test_incremental_update_new_record(self):
        """测试增量更新 - 添加新记录
        
        需求：5.4
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 添加第一条记录
            store.save_result(
                keyword='关键词1',
                city='城市1',
                year=2023,
                daily_average=1000.0,
                metadata={'province': '省1', 'city_code': '1', 'status': 'success'}
            )
            
            assert store.get_result_count() == 1
            
            # 添加第二条不同的记录
            store.save_result(
                keyword='关键词2',
                city='城市2',
                year=2023,
                daily_average=2000.0,
                metadata={'province': '省2', 'city_code': '2', 'status': 'success'}
            )
            
            # 验证记录数增加
            assert store.get_result_count() == 2
    
    def test_incremental_update_existing_record(self):
        """测试增量更新 - 更新已有记录
        
        需求：5.4
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 添加初始记录
            store.save_result(
                keyword='关键词',
                city='城市',
                year=2023,
                daily_average=1000.0,
                metadata={'province': '省', 'city_code': '1', 'status': 'success'}
            )
            
            initial_count = store.get_result_count()
            assert initial_count == 1
            
            # 更新相同的记录（相同的keyword, city, year）
            store.save_result(
                keyword='关键词',
                city='城市',
                year=2023,
                daily_average=2000.0,
                metadata={'province': '省', 'city_code': '1', 'status': 'success'}
            )
            
            # 验证记录数不变
            assert store.get_result_count() == initial_count
            
            # 验证值已更新
            results = store.get_results()
            assert abs(results[0].daily_average - 2000.0) < 0.01
    
    def test_incremental_update_multiple_updates(self):
        """测试增量更新 - 多次更新同一记录
        
        需求：5.4
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 第一次保存
            store.save_result(
                keyword='关键词',
                city='城市',
                year=2023,
                daily_average=1000.0,
                metadata={'province': '省', 'city_code': '1', 'status': 'success'}
            )
            
            # 第二次更新
            store.save_result(
                keyword='关键词',
                city='城市',
                year=2023,
                daily_average=2000.0,
                metadata={'province': '省', 'city_code': '1', 'status': 'success'}
            )
            
            # 第三次更新
            store.save_result(
                keyword='关键词',
                city='城市',
                year=2023,
                daily_average=3000.0,
                metadata={'province': '省', 'city_code': '1', 'status': 'success'}
            )
            
            # 验证只有一条记录
            assert store.get_result_count() == 1
            
            # 验证值是最后一次更新的值
            results = store.get_results()
            assert abs(results[0].daily_average - 3000.0) < 0.01
    
    def test_load_existing_data_as_dataframe(self):
        """测试加载已有数据为DataFrame
        
        需求：5.4
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 添加测试数据
            store.save_result(
                keyword='关键词1',
                city='城市1',
                year=2023,
                daily_average=1000.0,
                metadata={'province': '省1', 'city_code': '1', 'status': 'success'}
            )
            
            store.save_result(
                keyword='关键词2',
                city='城市2',
                year=2022,
                daily_average=2000.0,
                metadata={'province': '省2', 'city_code': '2', 'status': 'success'}
            )
            
            # 加载为DataFrame
            df = store.load_existing_data()
            
            # 验证DataFrame内容
            assert len(df) == 2
            assert df.iloc[0]['keyword'] == '关键词1'
            assert df.iloc[1]['keyword'] == '关键词2'
    
    def test_export_empty_data(self):
        """测试导出空数据
        
        需求：5.2, 5.3
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 导出空数据为CSV
            csv_path = store.export_to_csv('empty.csv')
            df_csv = pd.read_csv(csv_path)
            assert len(df_csv) == 0
            
            # 导出空数据为JSON
            json_path = store.export_to_json('empty.json')
            with open(json_path, 'r', encoding='utf-8') as f:
                data_json = json.load(f)
            assert len(data_json) == 0
            
            # 导出空数据为Excel
            excel_path = store.export_to_excel('empty.xlsx')
            df_excel = pd.read_excel(excel_path, engine='openpyxl')
            assert len(df_excel) == 0
    
    def test_metadata_recording(self):
        """测试元数据记录
        
        需求：5.5
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 添加数据
            store.save_result(
                keyword='关键词',
                city='城市',
                year=2023,
                daily_average=1000.0,
                metadata={'province': '省', 'city_code': '1', 'status': 'success'}
            )
            
            # 导出数据
            store.export_to_csv('test.csv')
            
            # 获取元数据
            metadata = store.get_metadata()
            
            # 验证元数据存在
            assert 'last_export' in metadata
            assert metadata['last_export']['format'] == 'csv'
            assert metadata['last_export']['record_count'] == 1
    
    def test_save_with_error_message(self):
        """测试保存带错误信息的结果
        
        需求：5.1
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 保存失败的结果
            store.save_result(
                keyword='关键词',
                city='城市',
                year=2023,
                daily_average=0.0,
                metadata={
                    'province': '省',
                    'city_code': '1',
                    'status': 'failed',
                    'error_message': '网络错误'
                }
            )
            
            # 验证错误信息已保存
            results = store.get_results()
            assert len(results) == 1
            assert results[0].status == 'failed'
            assert results[0].error_message == '网络错误'
    
    def test_clear_results(self):
        """测试清空结果
        
        需求：5.1
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 添加数据
            store.save_result(
                keyword='关键词',
                city='城市',
                year=2023,
                daily_average=1000.0,
                metadata={'province': '省', 'city_code': '1', 'status': 'success'}
            )
            
            assert store.get_result_count() == 1
            
            # 清空结果
            store.clear_results()
            
            # 验证已清空
            assert store.get_result_count() == 0
    
    def test_get_result_count(self):
        """测试获取结果数量
        
        需求：5.1
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            store = DataStore(output_dir=temp_dir)
            
            # 初始为0
            assert store.get_result_count() == 0
            
            # 添加数据
            for i in range(5):
                store.save_result(
                    keyword=f'关键词{i}',
                    city='城市',
                    year=2023,
                    daily_average=1000.0 * i,
                    metadata={'province': '省', 'city_code': '1', 'status': 'success'}
                )
            
            # 验证数量
            assert store.get_result_count() == 5


class TestDataStoreProperties:
    """DataStore的属性测试
    
    使用属性测试验证系统的正确性属性。
    """
    
    @given(st.lists(index_result_strategy(), min_size=1, max_size=20))
    @settings(max_examples=100, deadline=None)
    def test_export_import_consistency_csv(self, results_data):
        """属性 8：数据导出格式一致性 - CSV格式
        
        验证：需求 5.2, 5.3
        
        对于任意爬取结果数据集，导出为CSV后再导入，
        应包含相同的数据记录（关键词、城市、年份、日均值）。
        
        Feature: baidu-index-scraper, Property 8: 数据导出格式一致性
        """
        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            # 初始化DataStore
            store = DataStore(output_dir=temp_dir)
            
            # 保存测试数据
            for data in results_data:
                store.save_result(
                    keyword=data['keyword'],
                    city=data['city'],
                    year=data['year'],
                    daily_average=data['daily_average'],
                    metadata={
                        'province': data['province'],
                        'city_code': data['city_code'],
                        'status': data['status']
                    }
                )
            
            # 导出为CSV
            csv_path = store.export_to_csv('test_export.csv')
            
            # 导入CSV数据（指定字符串列的数据类型以保留格式）
            df_imported = pd.read_csv(csv_path, dtype={'keyword': str, 'city': str, 'city_code': str})
            
            # 获取原始数据
            original_results = store.get_results()
            
            # 验证记录数量一致
            assert len(df_imported) == len(original_results), \
                f"导入的记录数 {len(df_imported)} 应该等于原始记录数 {len(original_results)}"
            
            # 验证关键字段的数据一致性
            for i, original in enumerate(original_results):
                imported_row = df_imported.iloc[i]
                
                # 字符串字段比较（转换为字符串以处理类型差异）
                assert str(imported_row['keyword']) == str(original.keyword), \
                    f"关键词不一致: {imported_row['keyword']} != {original.keyword}"
                assert str(imported_row['city']) == str(original.city), \
                    f"城市不一致: {imported_row['city']} != {original.city}"
                
                # 整数字段比较
                assert int(imported_row['year']) == int(original.year), \
                    f"年份不一致: {imported_row['year']} != {original.year}"
                
                # 浮点数比较使用近似相等
                assert abs(float(imported_row['daily_average']) - float(original.daily_average)) < 0.01, \
                    f"日均值不一致: {imported_row['daily_average']} != {original.daily_average}"
    
    @given(st.lists(index_result_strategy(), min_size=1, max_size=20))
    @settings(max_examples=100, deadline=None)
    def test_export_import_consistency_json(self, results_data):
        """属性 8：数据导出格式一致性 - JSON格式
        
        验证：需求 5.2, 5.3
        
        对于任意爬取结果数据集，导出为JSON后再导入，
        应包含相同的数据记录（关键词、城市、年份、日均值）。
        
        Feature: baidu-index-scraper, Property 8: 数据导出格式一致性
        """
        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            # 初始化DataStore
            store = DataStore(output_dir=temp_dir)
            
            # 保存测试数据
            for data in results_data:
                store.save_result(
                    keyword=data['keyword'],
                    city=data['city'],
                    year=data['year'],
                    daily_average=data['daily_average'],
                    metadata={
                        'province': data['province'],
                        'city_code': data['city_code'],
                        'status': data['status']
                    }
                )
            
            # 导出为JSON
            json_path = store.export_to_json('test_export.json')
            
            # 导入JSON数据
            with open(json_path, 'r', encoding='utf-8') as f:
                imported_data = json.load(f)
            
            # 获取原始数据
            original_results = store.get_results()
            
            # 验证记录数量一致
            assert len(imported_data) == len(original_results), \
                f"导入的记录数 {len(imported_data)} 应该等于原始记录数 {len(original_results)}"
            
            # 验证关键字段的数据一致性
            for i, original in enumerate(original_results):
                imported_record = imported_data[i]
                
                assert imported_record['keyword'] == original.keyword, \
                    f"关键词不一致: {imported_record['keyword']} != {original.keyword}"
                assert imported_record['city'] == original.city, \
                    f"城市不一致: {imported_record['city']} != {original.city}"
                assert imported_record['year'] == original.year, \
                    f"年份不一致: {imported_record['year']} != {original.year}"
                
                # 浮点数比较使用近似相等
                assert abs(imported_record['daily_average'] - original.daily_average) < 0.01, \
                    f"日均值不一致: {imported_record['daily_average']} != {original.daily_average}"
    
    @given(st.lists(index_result_strategy(), min_size=1, max_size=20))
    @settings(max_examples=100, deadline=None)
    def test_export_import_consistency_excel(self, results_data):
        """属性 8：数据导出格式一致性 - Excel格式
        
        验证：需求 5.2, 5.3
        
        对于任意爬取结果数据集，导出为Excel后再导入，
        应包含相同的数据记录（关键词、城市、年份、日均值）。
        
        Feature: baidu-index-scraper, Property 8: 数据导出格式一致性
        """
        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            # 初始化DataStore
            store = DataStore(output_dir=temp_dir)
            
            # 保存测试数据
            for data in results_data:
                store.save_result(
                    keyword=data['keyword'],
                    city=data['city'],
                    year=data['year'],
                    daily_average=data['daily_average'],
                    metadata={
                        'province': data['province'],
                        'city_code': data['city_code'],
                        'status': data['status']
                    }
                )
            
            # 导出为Excel
            excel_path = store.export_to_excel('test_export.xlsx')
            
            # 导入Excel数据
            df_imported = pd.read_excel(excel_path, engine='openpyxl')
            
            # 获取原始数据
            original_results = store.get_results()
            
            # 验证记录数量一致
            assert len(df_imported) == len(original_results), \
                f"导入的记录数 {len(df_imported)} 应该等于原始记录数 {len(original_results)}"
            
            # 验证关键字段的数据一致性
            for i, original in enumerate(original_results):
                imported_row = df_imported.iloc[i]
                
                # 字符串字段比较（转换为字符串以处理类型差异）
                assert str(imported_row['keyword']) == str(original.keyword), \
                    f"关键词不一致: {imported_row['keyword']} != {original.keyword}"
                assert str(imported_row['city']) == str(original.city), \
                    f"城市不一致: {imported_row['city']} != {original.city}"
                
                # 整数字段比较
                assert int(imported_row['year']) == int(original.year), \
                    f"年份不一致: {imported_row['year']} != {original.year}"
                
                # 浮点数比较使用近似相等
                assert abs(float(imported_row['daily_average']) - float(original.daily_average)) < 0.01, \
                    f"日均值不一致: {imported_row['daily_average']} != {original.daily_average}"

    @given(st.lists(index_result_strategy(), min_size=1, max_size=20))
    @settings(max_examples=100, deadline=None)
    def test_incremental_update_idempotency(self, results_data):
        """属性 9：增量更新幂等性
        
        验证：需求 5.4
        
        对于任意已存在的数据记录，重复爬取相同的（关键词、城市、年份）组合，
        应更新该记录而不是创建重复记录。
        
        Feature: baidu-index-scraper, Property 9: 增量更新幂等性
        """
        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            # 初始化DataStore
            store = DataStore(output_dir=temp_dir)
            
            # 去重：确保每个(keyword, city, year)组合只出现一次
            # 这样可以准确测试幂等性，而不受输入数据重复的影响
            unique_data = {}
            for data in results_data:
                key = (data['keyword'], data['city'], data['year'])
                if key not in unique_data:
                    unique_data[key] = data
            
            unique_results = list(unique_data.values())
            
            # 第一次保存所有数据
            for data in unique_results:
                store.save_result(
                    keyword=data['keyword'],
                    city=data['city'],
                    year=data['year'],
                    daily_average=data['daily_average'],
                    metadata={
                        'province': data['province'],
                        'city_code': data['city_code'],
                        'status': data['status']
                    }
                )
            
            # 记录第一次保存后的记录数
            first_count = store.get_result_count()
            
            # 验证：记录数应该等于唯一组合数
            assert first_count == len(unique_results), \
                f"第一次保存后记录数应等于唯一组合数: 实际={first_count}, 期望={len(unique_results)}"
            
            # 第二次保存相同的数据（使用不同的daily_average值来模拟更新）
            for data in unique_results:
                # 使用不同的daily_average值来模拟更新
                updated_average = data['daily_average'] + 100.0
                store.save_result(
                    keyword=data['keyword'],
                    city=data['city'],
                    year=data['year'],
                    daily_average=updated_average,
                    metadata={
                        'province': data['province'],
                        'city_code': data['city_code'],
                        'status': data['status']
                    }
                )
            
            # 记录第二次保存后的记录数
            second_count = store.get_result_count()
            
            # 验证：记录数应该保持不变（幂等性）
            assert first_count == second_count, \
                f"重复保存后记录数应保持不变: 第一次={first_count}, 第二次={second_count}"
            
            # 验证：每个记录的值应该是更新后的值
            results = store.get_results()
            for data in unique_results:
                # 查找对应的记录
                matching_result = None
                for result in results:
                    if (result.keyword == data['keyword'] and 
                        result.city == data['city'] and 
                        result.year == data['year']):
                        matching_result = result
                        break
                
                assert matching_result is not None, \
                    f"应该找到匹配的记录: keyword={data['keyword']}, city={data['city']}, year={data['year']}"
                
                # 验证值已更新
                expected_average = data['daily_average'] + 100.0
                assert abs(matching_result.daily_average - expected_average) < 0.01, \
                    f"记录应该被更新: 期望={expected_average}, 实际={matching_result.daily_average}"
            
            # 第三次保存相同的数据（再次验证幂等性）
            for data in unique_results:
                store.save_result(
                    keyword=data['keyword'],
                    city=data['city'],
                    year=data['year'],
                    daily_average=data['daily_average'],
                    metadata={
                        'province': data['province'],
                        'city_code': data['city_code'],
                        'status': data['status']
                    }
                )
            
            # 验证：记录数仍然保持不变
            third_count = store.get_result_count()
            assert first_count == third_count, \
                f"多次重复保存后记录数应保持不变: 第一次={first_count}, 第三次={third_count}"
