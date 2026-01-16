"""端到端测试

测试完整的工作流程：
- CLI命令测试
- 完整流程：爬取→存储→导出

需求：10.1, 10.2, 5.1, 5.2

注意：
- 这些测试需要有效的Cookie才能运行
- 测试使用较低的请求频率以避免触发反爬限制
"""

import pytest
import os
import tempfile
import shutil
from pathlib import Path

from src.cli import main, parse_args, parse_list, parse_years
from src.browser_scraper import BrowserScraper
from src.data_store import DataStore
from src.city_code_manager import CityCodeManager


# 跳过集成测试的标记
pytestmark = pytest.mark.integration


class TestCLIParsing:
    """CLI参数解析测试（离线）"""
    
    def test_parse_args_basic(self):
        """测试基本参数解析
        
        需求：10.2
        """
        args = parse_args(['-k', '旅游', '-c', '全国', '-y', '2024'])
        
        assert args.keywords == '旅游'
        assert args.cities == '全国'
        assert args.years == '2024'
        assert args.format == 'csv'  # 默认值
        assert args.interactive is False
        
        print("✓ 基本参数解析正确")
    
    def test_parse_args_multiple_values(self):
        """测试多值参数解析
        
        需求：10.2
        """
        args = parse_args([
            '-k', '旅游,美食,购物',
            '-c', '北京,上海,广州',
            '-y', '2022,2023,2024'
        ])
        
        assert args.keywords == '旅游,美食,购物'
        assert args.cities == '北京,上海,广州'
        assert args.years == '2022,2023,2024'
        
        print("✓ 多值参数解析正确")
    
    def test_parse_args_output_options(self):
        """测试输出选项解析
        
        需求：10.2
        """
        args = parse_args([
            '-k', '旅游',
            '-y', '2024',
            '-o', 'output/result.xlsx',
            '-f', 'excel'
        ])
        
        assert args.output == 'output/result.xlsx'
        assert args.format == 'excel'
        
        print("✓ 输出选项解析正确")
    
    def test_parse_args_flags(self):
        """测试标志参数解析
        
        需求：10.2, 10.3
        """
        args = parse_args([
            '-k', '旅游',
            '-y', '2024',
            '--no-headless',
            '-v',
            '--delay', '5.0'
        ])
        
        assert args.no_headless is True
        assert args.verbose is True
        assert args.delay == 5.0
        
        print("✓ 标志参数解析正确")
    
    def test_parse_list(self):
        """测试列表解析函数"""
        assert parse_list('旅游,美食,购物') == ['旅游', '美食', '购物']
        assert parse_list('北京, 上海, 广州') == ['北京', '上海', '广州']
        assert parse_list('单个') == ['单个']
        assert parse_list('') == []
        assert parse_list(None) == []
        
        print("✓ 列表解析正确")
    
    def test_parse_years(self):
        """测试年份解析函数"""
        assert parse_years('2022,2023,2024') == [2022, 2023, 2024]
        assert parse_years('2024') == [2024]
        assert parse_years('') == []
        
        # 测试无效年份
        with pytest.raises(ValueError):
            parse_years('abc')
        
        print("✓ 年份解析正确")


class TestCLICityQuery:
    """CLI城市查询功能测试（离线）"""
    
    def test_list_provinces(self, capsys):
        """测试列出省份
        
        需求：3.5
        """
        exit_code = main(['--list-provinces'])
        
        assert exit_code == 0
        
        captured = capsys.readouterr()
        assert '省份列表' in captured.out
        assert '广东' in captured.out
        
        print("✓ 列出省份功能正确")
    
    def test_list_cities(self, capsys):
        """测试列出城市
        
        需求：3.5
        """
        exit_code = main(['--list-cities', '广东'])
        
        assert exit_code == 0
        
        captured = capsys.readouterr()
        assert '广东' in captured.out
        assert '广州' in captured.out
        assert '深圳' in captured.out
        
        print("✓ 列出城市功能正确")
    
    def test_search_city(self, capsys):
        """测试搜索城市
        
        需求：3.5
        """
        exit_code = main(['--search-city', '广州'])
        
        assert exit_code == 0
        
        captured = capsys.readouterr()
        assert '广州' in captured.out
        assert '广东' in captured.out
        
        print("✓ 搜索城市功能正确")


class TestEndToEndWorkflow:
    """端到端工作流程测试
    
    需要有效Cookie才能运行
    """
    
    @pytest.fixture
    def temp_output_dir(self):
        """创建临时输出目录"""
        temp_dir = tempfile.mkdtemp(prefix='baidu_index_test_')
        yield temp_dir
        # 清理
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.fixture
    def scraper(self):
        """创建BrowserScraper实例"""
        if not os.path.exists("credentials.yaml"):
            pytest.skip("credentials.yaml 文件不存在")
        
        scraper = BrowserScraper(
            config_path="config.yaml",
            credentials_path="credentials.yaml",
            headless=True
        )
        scraper.request_delay = 5  # 较长延迟
        
        yield scraper
        scraper.close()
    
    def test_complete_workflow_scrape_store_export(self, scraper, temp_output_dir):
        """测试完整工作流程：爬取→存储→导出
        
        需求：2.1, 5.1, 5.2
        """
        # 验证凭证
        if not scraper.validate_credentials():
            pytest.skip("Cookie无效，跳过测试")
        
        # 1. 爬取数据
        keyword = "旅游"
        city_name = "全国"
        year = 2024
        
        result = scraper.fetch_by_city_name(keyword, city_name, year)
        
        assert result is not None
        assert result['daily_average'] is not None
        assert result['daily_average'] >= 0
        
        print(f"  爬取成功: {keyword} {city_name} {year}年 日均值={result['daily_average']}")
        
        # 2. 存储数据
        data_store = DataStore(output_dir=temp_output_dir)
        data_store.save_result(
            keyword=result['keyword'],
            city=result['city'],
            year=result['year'],
            daily_average=result['daily_average'],
            metadata={
                'province': result.get('province', ''),
                'city_code': result.get('city_code', ''),
                'status': 'success'
            }
        )
        
        # 验证存储
        all_results = data_store.get_results()
        assert len(all_results) == 1
        assert all_results[0].keyword == keyword
        
        print(f"  存储成功: {len(all_results)} 条记录")
        
        # 3. 导出CSV
        csv_path = os.path.join(temp_output_dir, 'result.csv')
        data_store.export_to_csv(csv_path)
        assert os.path.exists(csv_path)
        
        # 验证CSV内容
        with open(csv_path, 'r', encoding='utf-8') as f:
            content = f.read()
            assert keyword in content
            assert str(year) in content
        
        print(f"  CSV导出成功: {csv_path}")
        
        # 4. 导出JSON
        json_path = os.path.join(temp_output_dir, 'result.json')
        data_store.export_to_json(json_path)
        assert os.path.exists(json_path)
        
        print(f"  JSON导出成功: {json_path}")
        
        # 5. 导出Excel
        excel_path = os.path.join(temp_output_dir, 'result.xlsx')
        data_store.export_to_excel(excel_path)
        assert os.path.exists(excel_path)
        
        print(f"  Excel导出成功: {excel_path}")
        
        print("✓ 完整工作流程测试通过")
    
    def test_cli_validate_command(self, capsys):
        """测试CLI验证命令
        
        需求：10.1
        """
        if not os.path.exists("credentials.yaml"):
            pytest.skip("credentials.yaml 文件不存在")
        
        exit_code = main(['--validate'])
        
        captured = capsys.readouterr()
        
        if exit_code == 0:
            assert '凭证有效' in captured.out
            print("✓ CLI验证命令测试通过（凭证有效）")
        else:
            assert '凭证无效' in captured.out or '过期' in captured.out
            pytest.skip("Cookie无效，跳过测试")
    
    def test_cli_batch_query(self, temp_output_dir, capsys):
        """测试CLI批量查询命令
        
        需求：10.1, 10.2
        """
        if not os.path.exists("credentials.yaml"):
            pytest.skip("credentials.yaml 文件不存在")
        
        output_path = os.path.join(temp_output_dir, 'cli_result.csv')
        
        # 使用最小数据集，较长延迟
        exit_code = main([
            '-k', '旅游',
            '-c', '全国',
            '-y', '2024',
            '-o', output_path,
            '-f', 'csv',
            '--delay', '5'
        ])
        
        captured = capsys.readouterr()
        
        # 检查是否因为凭证问题失败
        if '认证错误' in captured.out or '凭证无效' in captured.out:
            pytest.skip("Cookie无效，跳过测试")
        
        # 验证执行结果
        if exit_code in [0, 1]:  # 0=全部成功, 1=部分成功
            assert os.path.exists(output_path), "输出文件应该存在"
            print(f"✓ CLI批量查询测试通过，输出文件: {output_path}")
        else:
            # 打印输出以便调试
            print(f"CLI输出: {captured.out}")
            pytest.fail(f"CLI命令失败，退出码: {exit_code}")


class TestCLIErrorHandling:
    """CLI错误处理测试（离线）"""
    
    def test_missing_keywords(self, capsys):
        """测试缺少关键词参数
        
        需求：10.4
        """
        exit_code = main(['-y', '2024'])
        
        assert exit_code == 2
        
        captured = capsys.readouterr()
        assert '关键词' in captured.out or 'keywords' in captured.out.lower()
        
        print("✓ 缺少关键词错误处理正确")
    
    def test_missing_years(self, capsys):
        """测试缺少年份参数
        
        需求：10.4
        """
        exit_code = main(['-k', '旅游'])
        
        assert exit_code == 2
        
        captured = capsys.readouterr()
        assert '年份' in captured.out or 'years' in captured.out.lower()
        
        print("✓ 缺少年份错误处理正确")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
