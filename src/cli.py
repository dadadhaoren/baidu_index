"""命令行接口模块

该模块提供百度指数爬虫的命令行接口，支持：
- 单次查询模式
- 批量查询模式
- 交互式模式
- 进度显示

使用BrowserScraper（基于DrissionPage）进行数据爬取。

需求：10.1, 10.2, 10.3, 10.4, 10.5
"""

import argparse
import sys
import logging
from typing import List, Optional

from src.browser_scraper import BrowserScraper
from src.city_code_manager import CityCodeManager
from src.data_store import DataStore
from src.task_manager import TaskManager
from src.logger import setup_logging
from src.error_handler import (
    AuthenticationError,
    CityCodeError,
    ScraperError,
    ConfigError
)


def parse_args(args: List[str] = None) -> argparse.Namespace:
    """解析命令行参数
    
    Args:
        args: 命令行参数列表，如果为None则使用sys.argv
        
    Returns:
        解析后的参数命名空间
        
    需求：10.1, 10.2, 10.3, 10.4
    """
    parser = argparse.ArgumentParser(
        prog='baidu-index',
        description='百度指数爬虫工具 - 获取关键词的年度搜索指数日均值',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  # 单关键词查询
  python -m src.cli -k 旅游 -c 全国 -y 2024
  
  # 多关键词、多城市、多年份批量查询
  python -m src.cli -k 旅游,美食 -c 北京,上海 -y 2023,2024
  
  # 指定输出格式和文件
  python -m src.cli -k 旅游 -c 全国 -y 2024 -f excel -o output/result.xlsx
  
  # 交互式模式
  python -m src.cli --interactive
  
  # 显示浏览器窗口（调试用）
  python -m src.cli -k 旅游 -c 全国 -y 2024 --no-headless
'''
    )
    
    # 查询参数
    parser.add_argument(
        '-k', '--keywords',
        type=str,
        help='关键词，多个用逗号分隔（如：旅游,美食,购物）'
    )
    parser.add_argument(
        '-c', '--cities',
        type=str,
        default='全国',
        help='城市名称，多个用逗号分隔（如：北京,上海,广州），默认为"全国"'
    )
    parser.add_argument(
        '-y', '--years',
        type=str,
        help='年份，多个用逗号分隔（如：2022,2023,2024）'
    )
    
    # 输出参数
    parser.add_argument(
        '-o', '--output',
        type=str,
        help='输出文件路径（如：output/result.csv）'
    )
    parser.add_argument(
        '-f', '--format',
        type=str,
        choices=['csv', 'json', 'excel'],
        default='csv',
        help='输出格式：csv, json, excel（默认：csv）'
    )
    
    # 配置参数
    parser.add_argument(
        '--config',
        type=str,
        default='config.yaml',
        help='配置文件路径（默认：config.yaml）'
    )
    parser.add_argument(
        '--credentials',
        type=str,
        default='credentials.yaml',
        help='凭证文件路径（默认：credentials.yaml）'
    )
    
    # 运行模式
    parser.add_argument(
        '-i', '--interactive',
        action='store_true',
        help='启用交互式模式'
    )
    parser.add_argument(
        '--no-headless',
        action='store_true',
        help='显示浏览器窗口（调试用）'
    )
    parser.add_argument(
        '--delay',
        type=float,
        default=3.0,
        help='请求间隔时间（秒），默认3秒'
    )
    
    # 其他
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='显示详细日志'
    )
    parser.add_argument(
        '--validate',
        action='store_true',
        help='仅验证凭证有效性'
    )
    parser.add_argument(
        '--list-provinces',
        action='store_true',
        help='列出所有省份'
    )
    parser.add_argument(
        '--list-cities',
        type=str,
        metavar='PROVINCE',
        help='列出指定省份的所有城市'
    )
    parser.add_argument(
        '--search-city',
        type=str,
        metavar='KEYWORD',
        help='搜索城市名称'
    )
    parser.add_argument(
        '--all-cities',
        action='store_true',
        help='爬取所有城市（362个）的数据'
    )
    parser.add_argument(
        '--provinces',
        type=str,
        metavar='PROVINCES',
        help='指定省份（与--all-cities配合使用），多个用逗号分隔'
    )
    parser.add_argument(
        '--save-interval',
        type=int,
        default=10,
        help='每爬取多少个城市保存一次数据（默认10）'
    )
    
    return parser.parse_args(args)


def parse_list(value: str) -> List[str]:
    """解析逗号分隔的列表
    
    Args:
        value: 逗号分隔的字符串
        
    Returns:
        字符串列表
    """
    if not value:
        return []
    return [item.strip() for item in value.split(',') if item.strip()]


def parse_years(value: str) -> List[int]:
    """解析年份列表
    
    Args:
        value: 逗号分隔的年份字符串
        
    Returns:
        年份整数列表
    """
    if not value:
        return []
    years = []
    for item in value.split(','):
        item = item.strip()
        if item:
            try:
                years.append(int(item))
            except ValueError:
                raise ValueError(f"无效的年份: {item}")
    return years


def interactive_mode(scraper: BrowserScraper, data_store: DataStore) -> None:
    """交互式模式
    
    Args:
        scraper: 爬虫引擎实例
        data_store: 数据存储实例
        
    需求：10.5
    """
    print("\n=== 百度指数爬虫 - 交互式模式 ===\n")
    
    while True:
        try:
            # 输入关键词
            keywords_input = input("请输入关键词（多个用逗号分隔，输入q退出）: ").strip()
            if keywords_input.lower() == 'q':
                print("退出程序")
                break
            
            keywords = parse_list(keywords_input)
            if not keywords:
                print("错误：请输入至少一个关键词")
                continue
            
            # 输入城市
            cities_input = input("请输入城市（多个用逗号分隔，默认为全国）: ").strip()
            cities = parse_list(cities_input) if cities_input else ['全国']
            
            # 输入年份
            years_input = input("请输入年份（多个用逗号分隔）: ").strip()
            try:
                years = parse_years(years_input)
                if not years:
                    print("错误：请输入至少一个年份")
                    continue
            except ValueError as e:
                print(f"错误：{e}")
                continue
            
            # 确认执行
            total_tasks = len(keywords) * len(cities) * len(years)
            print(f"\n将执行 {total_tasks} 个查询任务:")
            print(f"  关键词: {', '.join(keywords)}")
            print(f"  城市: {', '.join(cities)}")
            print(f"  年份: {', '.join(map(str, years))}")
            
            confirm = input("\n确认执行？(y/n): ").strip().lower()
            if confirm != 'y':
                print("已取消")
                continue
            
            # 执行爬取
            print("\n开始爬取...")
            results = scraper.fetch_batch(keywords, cities, years)
            
            # 保存结果
            for result in results:
                if result.get('daily_average') is not None:
                    data_store.save_result(
                        keyword=result['keyword'],
                        city=result['city'],
                        year=result['year'],
                        daily_average=result['daily_average'],
                        metadata={
                            'province': result.get('province', ''),
                            'city_code': result.get('city_code', ''),
                            'status': 'success' if 'error' not in result else 'failed'
                        }
                    )
            
            # 显示结果
            print("\n=== 爬取结果 ===")
            success_count = 0
            for result in results:
                if 'error' in result:
                    print(f"  ✗ {result['keyword']} | {result['city']} | {result['year']} - 错误: {result['error']}")
                else:
                    print(f"  ✓ {result['keyword']} | {result['city']} | {result['year']} - 日均值: {result['daily_average']}")
                    success_count += 1
            
            print(f"\n完成: {success_count}/{len(results)} 成功")
            
            # 询问是否导出
            export = input("\n是否导出结果？(csv/json/excel/n): ").strip().lower()
            if export in ['csv', 'json', 'excel']:
                filename = input("请输入文件名（不含扩展名）: ").strip()
                if filename:
                    ext = {'csv': '.csv', 'json': '.json', 'excel': '.xlsx'}[export]
                    filepath = f"output/{filename}{ext}"
                    if export == 'csv':
                        data_store.export_to_csv(filepath)
                    elif export == 'json':
                        data_store.export_to_json(filepath)
                    else:
                        data_store.export_to_excel(filepath)
                    print(f"已导出到: {filepath}")
            
            print()
            
        except KeyboardInterrupt:
            print("\n\n用户中断，退出程序")
            break
        except Exception as e:
            print(f"\n错误: {e}")
            continue


def run_batch(
    scraper: BrowserScraper,
    data_store: DataStore,
    keywords: List[str],
    cities: List[str],
    years: List[int],
    output_path: Optional[str],
    output_format: str,
    delay: float
) -> int:
    """执行批量爬取
    
    使用BrowserScraper.fetch_batch方法，支持多关键词并列爬取（最多5个关键词同时对比）。
    
    Args:
        scraper: 爬虫引擎实例
        data_store: 数据存储实例
        keywords: 关键词列表
        cities: 城市列表
        years: 年份列表
        output_path: 输出文件路径
        output_format: 输出格式
        delay: 请求间隔
        
    Returns:
        退出码（0=成功，1=部分失败，2=全部失败）
        
    需求：10.5
    """
    import time
    from datetime import datetime
    
    total_tasks = len(keywords) * len(cities) * len(years)
    use_multi_keyword = len(keywords) > 1
    
    print(f"\n开始批量爬取: {len(keywords)}关键词 × {len(cities)}城市 × {len(years)}年份 = {total_tasks}任务")
    if use_multi_keyword:
        print(f"使用多关键词并列爬取模式（每次最多5个关键词）")
    print(f"请求间隔: {delay}秒\n")
    
    start_time = datetime.now()
    
    # 使用BrowserScraper.fetch_batch方法（支持多关键词并列爬取）
    scraper.request_delay = delay
    results = scraper.fetch_batch(keywords, cities, years, use_multi_keyword=use_multi_keyword)
    
    end_time = datetime.now()
    duration = end_time - start_time
    
    # 保存结果到数据存储
    success_count = 0
    fail_count = 0
    for result in results:
        if result.get('daily_average') is not None and 'error' not in result:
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
            success_count += 1
        else:
            fail_count += 1
            data_store.save_result(
                keyword=result['keyword'],
                city=result['city'],
                year=result['year'],
                daily_average=0,
                metadata={
                    'province': result.get('province', ''),
                    'city_code': result.get('city_code', ''),
                    'status': 'failed',
                    'error': result.get('error', 'Unknown error')
                }
            )
    
    # 显示报告
    success_rate = (success_count / total_tasks * 100) if total_tasks > 0 else 0
    print(f"\n=== 执行报告 ===")
    print(f"总任务数: {total_tasks}")
    print(f"成功: {success_count}")
    print(f"失败: {fail_count}")
    print(f"成功率: {success_rate:.1f}%")
    print(f"耗时: {duration}")
    
    # 显示失败任务
    failed_results = [r for r in results if 'error' in r]
    if failed_results:
        print(f"\n失败任务:")
        for result in failed_results[:10]:  # 最多显示10个
            print(f"  - {result['keyword']} | {result['city']} | {result['year']}: {result.get('error', 'Unknown')}")
        if len(failed_results) > 10:
            print(f"  ... 还有 {len(failed_results) - 10} 个失败任务")
    
    # 导出结果
    if output_path and data_store.get_results():
        print(f"\n导出结果到: {output_path}")
        if output_format == 'csv':
            data_store.export_to_csv(output_path)
        elif output_format == 'json':
            data_store.export_to_json(output_path)
        elif output_format == 'excel':
            data_store.export_to_excel(output_path)
        print("导出完成")
    elif data_store.get_results():
        # 没有指定输出文件时，自动导出到默认文件
        from datetime import datetime as dt
        timestamp = dt.now().strftime("%Y%m%d_%H%M%S")
        # 只传文件名，不包含目录（data_store会自动添加output_dir）
        default_csv = f"result_{timestamp}.csv"
        default_json = f"result_{timestamp}.json"
        print(f"\n自动导出结果到: output/{default_csv}")
        data_store.export_to_csv(default_csv)
        data_store.export_to_json(default_json)
        print(f"导出完成: output/{default_csv}, output/{default_json}")
    
    # 返回退出码
    if fail_count == 0:
        return 0
    elif success_count > 0:
        return 1
    else:
        return 2


def main(args: List[str] = None) -> int:
    """主入口函数
    
    Args:
        args: 命令行参数列表
        
    Returns:
        退出码
        
    需求：10.1, 10.2
    """
    parsed_args = parse_args(args)
    
    # 设置日志
    log_level = 'DEBUG' if parsed_args.verbose else 'INFO'
    setup_logging(log_level=log_level)
    logger = logging.getLogger(__name__)
    
    # 城市查询功能（不需要爬虫）
    city_manager = CityCodeManager()
    
    if parsed_args.list_provinces:
        print("\n=== 省份列表 ===")
        for province in city_manager.get_all_provinces():
            print(f"  {province}")
        return 0
    
    if parsed_args.list_cities:
        province = parsed_args.list_cities
        cities = city_manager.get_cities_by_province(province)
        if cities:
            print(f"\n=== {province} 城市列表 ===")
            for city in cities:
                print(f"  {city['city']} (编码: {city['code']})")
        else:
            print(f"未找到省份: {province}")
        return 0
    
    if parsed_args.search_city:
        keyword = parsed_args.search_city
        results = city_manager.search_city(keyword)
        if results:
            print(f"\n=== 搜索结果: '{keyword}' ===")
            for city in results:
                print(f"  {city['city']} ({city['province']}) - 编码: {city['code']}")
        else:
            print(f"未找到匹配的城市: {keyword}")
        return 0
    
    # 初始化爬虫
    try:
        scraper = BrowserScraper(
            config_path=parsed_args.config,
            credentials_path=parsed_args.credentials,
            headless=not parsed_args.no_headless,
            city_code_manager=city_manager
        )
    except Exception as e:
        logger.error(f"初始化爬虫失败: {e}")
        print(f"错误: 初始化爬虫失败 - {e}")
        return 2
    
    try:
        # 验证凭证
        if parsed_args.validate:
            print("验证凭证...")
            if scraper.validate_credentials():
                print("✓ 凭证有效")
                return 0
            else:
                print("✗ 凭证无效或已过期")
                return 1
        
        # 初始化数据存储
        data_store = DataStore()
        
        # 交互式模式
        if parsed_args.interactive:
            interactive_mode(scraper, data_store)
            return 0
        
        # 批量模式 - 检查必要参数
        if not parsed_args.keywords:
            print("错误: 请指定关键词 (-k/--keywords)")
            print("使用 --help 查看帮助")
            return 2
        
        if not parsed_args.years:
            print("错误: 请指定年份 (-y/--years)")
            print("使用 --help 查看帮助")
            return 2
        
        # 解析参数
        keywords = parse_list(parsed_args.keywords)
        cities = parse_list(parsed_args.cities)
        try:
            years = parse_years(parsed_args.years)
        except ValueError as e:
            print(f"错误: {e}")
            return 2
        
        # 爬取所有城市模式
        if parsed_args.all_cities:
            provinces = parse_list(parsed_args.provinces) if parsed_args.provinces else None
            
            province_str = f"省份: {', '.join(provinces)}" if provinces else "所有省份（362个城市）"
            print(f"\n=== 爬取所有城市模式 ===")
            print(f"关键词: {', '.join(keywords)}")
            print(f"年份: {', '.join(map(str, years))}")
            print(f"{province_str}")
            print(f"保存间隔: 每 {parsed_args.save_interval} 个城市")
            print()
            
            def progress_callback(completed, total, city, results):
                pct = completed / total * 100 if total > 0 else 0
                print(f"进度: {pct:.1f}% ({completed}/{total}) - 当前: {city}")
            
            try:
                results = scraper.fetch_all_cities(
                    keywords=keywords,
                    years=years,
                    provinces=provinces,
                    include_nationwide=True,
                    save_interval=parsed_args.save_interval,
                    output_file=parsed_args.output.replace('.csv', '').replace('.json', '').replace('.xlsx', '') if parsed_args.output else None,
                    data_store=data_store,
                    on_progress=progress_callback
                )
                
                success_count = sum(1 for r in results if r.get('daily_average') is not None)
                print(f"\n爬取完成: 总计 {len(results)} 条, 成功 {success_count} 条")
                return 0 if success_count > 0 else 1
                
            except AuthenticationError as e:
                print(f"认证错误: {e}")
                return 2
            except Exception as e:
                print(f"爬取错误: {e}")
                return 2
        
        # 执行批量爬取
        return run_batch(
            scraper=scraper,
            data_store=data_store,
            keywords=keywords,
            cities=cities,
            years=years,
            output_path=parsed_args.output,
            output_format=parsed_args.format,
            delay=parsed_args.delay
        )
        
    except AuthenticationError as e:
        logger.error(f"认证错误: {e}")
        print(f"认证错误: {e}")
        print("请检查 credentials.yaml 中的Cookie是否正确")
        return 2
    except KeyboardInterrupt:
        print("\n用户中断")
        return 130
    except Exception as e:
        logger.exception(f"未知错误: {e}")
        print(f"错误: {e}")
        return 2
    finally:
        scraper.close()


if __name__ == '__main__':
    sys.exit(main())
