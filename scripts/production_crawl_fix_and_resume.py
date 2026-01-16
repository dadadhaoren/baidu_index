"""生产环境爬取脚本 - 修复零值数据并继续爬取剩余城市

功能：
1. 读取已有的CSV文件，识别需要重新爬取的数据：
   - 零值记录（daily_average=0.0，可能是反爬虫导致）
   - 未完成的城市（没有2022年数据的城市）
2. 使用反爬虫缓解策略重新爬取
3. 每30个城市休息30分钟，避免触发反爬虫

反爬虫缓解策略：
- 请求延迟：5秒（比默认3秒更长）
- 每30个城市休息30分钟
- 每个城市完成后立即保存数据

使用方法：
    python scripts/production_crawl_fix_and_resume.py [已有的CSV文件路径]
    
示例：
    python scripts/production_crawl_fix_and_resume.py output/production_all_cities_20260116_020118_interrupted.csv
"""

import sys
import logging
import csv
import time
from datetime import datetime
from pathlib import Path
from collections import defaultdict

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.browser_scraper import BrowserScraper
from src.data_store import DataStore
from src.city_code_manager import CityCodeManager

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/production_crawl.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# 反爬虫缓解配置
REQUEST_DELAY = 5  # 请求延迟（秒），比默认3秒更长
CITIES_BEFORE_REST = 30  # 每爬取多少个城市后休息
REST_DURATION_MINUTES = 30  # 休息时长（分钟）


def load_existing_data(csv_file):
    """从CSV文件中加载已有数据
    
    Args:
        csv_file: CSV文件路径
        
    Returns:
        tuple: (完整数据的城市集合, 零值记录字典, 所有已有数据列表)
    """
    completed_cities = set()  # 有完整数据（非零值）的城市
    zero_value_records = defaultdict(list)  # 零值记录：{城市: [(关键词, 年份), ...]}
    all_existing_data = []  # 所有已有数据
    
    try:
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                all_existing_data.append(row)
                city = row['city']
                year = row['year']
                daily_avg = float(row['daily_average'])
                keyword = row['keyword']
                
                # 记录零值
                if daily_avg == 0.0:
                    zero_value_records[city].append((keyword, int(year)))
                
                # 统计有2022年非零数据的城市（说明该城市数据完整）
                if year == '2022' and daily_avg > 0:
                    completed_cities.add(city)
        
        logger.info(f"从 {csv_file} 加载了 {len(all_existing_data)} 条数据")
        logger.info(f"完整数据的城市: {len(completed_cities)} 个")
        logger.info(f"有零值记录的城市: {len(zero_value_records)} 个")
        
        # 统计零值记录总数
        total_zeros = sum(len(records) for records in zero_value_records.values())
        logger.info(f"零值记录总数: {total_zeros} 条")
        
        return completed_cities, zero_value_records, all_existing_data
    except Exception as e:
        logger.error(f"加载已有数据失败: {e}")
        return set(), defaultdict(list), []


def get_cities_to_crawl(city_manager, completed_cities, zero_value_records):
    """确定需要爬取的城市列表
    
    Args:
        city_manager: CityCodeManager实例
        completed_cities: 已完成的城市集合
        zero_value_records: 零值记录字典
        
    Returns:
        list: 需要爬取的城市列表（包含城市信息字典）
    """
    all_cities = city_manager.get_all_cities()
    all_city_names = {city['city'] for city in all_cities}
    
    # 需要爬取的城市：
    # 1. 未完成的城市（不在completed_cities中）
    # 2. 有零值记录的城市（需要重新爬取）
    cities_to_crawl = set()
    
    # 添加未完成的城市
    for city in all_city_names:
        if city not in completed_cities:
            cities_to_crawl.add(city)
    
    # 添加有零值记录的城市
    for city in zero_value_records.keys():
        cities_to_crawl.add(city)
    
    # 转换为城市信息列表
    cities_info = []
    for city in all_cities:
        if city['city'] in cities_to_crawl:
            cities_info.append(city)
    
    # 按城市名排序
    cities_info.sort(key=lambda x: x['city'])
    
    return cities_info


def take_rest(rest_minutes):
    """休息指定时间
    
    Args:
        rest_minutes: 休息时长（分钟）
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"🛑 开始休息 {rest_minutes} 分钟，避免触发反爬虫...")
    logger.info(f"{'='*60}")
    
    rest_seconds = rest_minutes * 60
    start_time = datetime.now()
    end_time_str = (datetime.now().replace(second=0, microsecond=0) + 
                    __import__('datetime').timedelta(minutes=rest_minutes)).strftime('%H:%M')
    
    print(f"\n⏸️  休息中... 预计 {end_time_str} 恢复")
    
    # 每分钟显示一次进度
    for i in range(rest_minutes):
        time.sleep(60)
        remaining = rest_minutes - i - 1
        if remaining > 0:
            print(f"   剩余 {remaining} 分钟...")
    
    logger.info(f"✅ 休息结束，继续爬取")
    print(f"✅ 休息结束，继续爬取\n")


def merge_results(existing_data, new_results, output_file):
    """合并已有数据和新爬取的数据
    
    新数据会覆盖旧数据中的零值记录
    
    Args:
        existing_data: 已有数据列表
        new_results: 新爬取的结果列表
        output_file: 输出文件路径
    """
    # 创建新数据的索引：(keyword, city, year) -> result
    new_data_index = {}
    for result in new_results:
        key = (result['keyword'], result['city'], str(result['year']))
        new_data_index[key] = result
    
    # 合并数据
    merged_data = []
    updated_count = 0
    
    for row in existing_data:
        key = (row['keyword'], row['city'], row['year'])
        
        if key in new_data_index:
            # 用新数据替换
            new_result = new_data_index[key]
            merged_row = {
                'keyword': new_result['keyword'],
                'city': new_result['city'],
                'province': new_result.get('province', row.get('province', '')),
                'city_code': new_result.get('city_code', row.get('city_code', '')),
                'year': str(new_result['year']),
                'daily_average': new_result.get('daily_average') or 0,
                'crawl_time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'status': 'success' if new_result.get('daily_average') else 'failed',
                'error_message': new_result.get('error', '')
            }
            merged_data.append(merged_row)
            updated_count += 1
            # 从索引中移除已处理的数据
            del new_data_index[key]
        else:
            # 保留原数据
            merged_data.append(row)
    
    # 添加新城市的数据（不在原数据中的）
    for key, result in new_data_index.items():
        merged_row = {
            'keyword': result['keyword'],
            'city': result['city'],
            'province': result.get('province', ''),
            'city_code': result.get('city_code', ''),
            'year': str(result['year']),
            'daily_average': result.get('daily_average') or 0,
            'crawl_time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'status': 'success' if result.get('daily_average') else 'failed',
            'error_message': result.get('error', '')
        }
        merged_data.append(merged_row)
    
    # 保存合并后的数据
    fieldnames = ['keyword', 'city', 'province', 'city_code', 'year', 
                  'daily_average', 'crawl_time', 'status', 'error_message']
    
    with open(output_file, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(merged_data)
    
    logger.info(f"合并完成: 更新了 {updated_count} 条记录，新增了 {len(new_data_index)} 条记录")
    logger.info(f"合并后总记录数: {len(merged_data)}")
    
    return merged_data


def main():
    """主函数"""
    # 爬取参数
    keywords = ["人工智能", "机器人", "黑洞", "超级月亮", "日全食"]
    years = list(range(2011, 2023))  # 2011-2022
    
    # 检查命令行参数
    if len(sys.argv) > 1:
        previous_csv = sys.argv[1]
        logger.info(f"使用指定的CSV文件: {previous_csv}")
    else:
        # 默认使用最新的interrupted文件
        previous_csv = "output/production_all_cities_20260116_020118_interrupted.csv"
        logger.info(f"使用默认CSV文件: {previous_csv}")
    
    # 检查文件是否存在
    if not Path(previous_csv).exists():
        logger.error(f"CSV文件不存在: {previous_csv}")
        print(f"错误: CSV文件不存在: {previous_csv}")
        return
    
    # 加载已有数据
    completed_cities, zero_value_records, existing_data = load_existing_data(previous_csv)
    
    # 获取城市管理器
    city_manager = CityCodeManager()
    
    # 确定需要爬取的城市
    cities_to_crawl = get_cities_to_crawl(city_manager, completed_cities, zero_value_records)
    
    if not cities_to_crawl:
        logger.info("所有城市数据已完整，无需爬取")
        print("所有城市数据已完整，无需爬取")
        return
    
    # 生成输出文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"output/production_fix_and_resume_{timestamp}"
    merged_output = f"output/production_all_cities_merged_{timestamp}.csv"
    
    # 统计信息
    total_cities = len(city_manager.get_all_cities())
    zero_cities = len(zero_value_records)
    remaining_cities = len(cities_to_crawl)
    
    logger.info("=" * 80)
    logger.info("修复零值数据并继续爬取剩余城市")
    logger.info("=" * 80)
    logger.info(f"关键词: {keywords}")
    logger.info(f"年份范围: {years[0]}-{years[-1]} ({len(years)}年)")
    logger.info(f"总城市数: {total_cities}")
    logger.info(f"已完成（非零值）: {len(completed_cities)}")
    logger.info(f"有零值记录: {zero_cities}")
    logger.info(f"需要爬取: {remaining_cities}")
    logger.info(f"输出文件: {output_file}")
    logger.info(f"合并输出: {merged_output}")
    logger.info("=" * 80)
    logger.info(f"反爬虫缓解策略:")
    logger.info(f"  - 请求延迟: {REQUEST_DELAY}秒")
    logger.info(f"  - 每 {CITIES_BEFORE_REST} 个城市休息 {REST_DURATION_MINUTES} 分钟")
    logger.info("=" * 80)
    
    # 计算任务量
    total_data_points = len(keywords) * remaining_cities * len(years)
    total_requests = remaining_cities * len(years)
    
    # 计算预计时间（包含休息时间）
    rest_count = remaining_cities // CITIES_BEFORE_REST
    crawl_hours = total_requests * REQUEST_DELAY / 3600
    rest_hours = rest_count * REST_DURATION_MINUTES / 60
    total_hours = crawl_hours + rest_hours
    
    logger.info(f"预计数据点: {total_data_points:,}")
    logger.info(f"预计请求数: {total_requests:,}")
    logger.info(f"预计休息次数: {rest_count}")
    logger.info(f"预计总耗时: {total_hours:.1f}小时（爬取{crawl_hours:.1f}h + 休息{rest_hours:.1f}h）")
    
    # 显示需要爬取的城市
    city_names = [c['city'] for c in cities_to_crawl]
    logger.info(f"\n需要爬取的城市 (前20个): {', '.join(city_names[:20])}")
    if len(city_names) > 20:
        logger.info(f"... 还有 {len(city_names) - 20} 个城市")
    
    # 确认开始
    print("\n" + "=" * 80)
    print("准备开始爬取，请确认：")
    print(f"  - 关键词: {', '.join(keywords)}")
    print(f"  - 需要爬取的城市: {remaining_cities}")
    print(f"  - 年份: {years[0]}-{years[-1]}")
    print(f"  - 数据点: {total_data_points:,}")
    print(f"  - 请求延迟: {REQUEST_DELAY}秒")
    print(f"  - 每 {CITIES_BEFORE_REST} 个城市休息 {REST_DURATION_MINUTES} 分钟")
    print(f"  - 预计时间: {total_hours:.1f}小时")
    print("=" * 80)
    
    response = input("\n是否继续？(yes/no): ").strip().lower()
    if response not in ['yes', 'y', '是']:
        logger.info("用户取消操作")
        print("已取消")
        return
    
    # 初始化数据存储
    data_store = DataStore()
    
    # 开始爬取
    start_time = datetime.now()
    logger.info(f"开始时间: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 增量保存配置
    all_new_results = []
    cities_completed = 0
    cities_since_rest = 0

    
    try:
        with BrowserScraper(headless=True) as scraper:
            # 设置更长的请求延迟
            scraper.request_delay = REQUEST_DELAY
            
            # 验证凭证
            logger.info("验证登录凭证...")
            if not scraper.validate_credentials():
                logger.error("凭证验证失败，请检查credentials.yaml")
                return
            logger.info("凭证验证成功")
            
            # 分批爬取
            logger.info("开始批量爬取...")
            logger.info(f"保存策略：每完成1个城市立即保存")
            logger.info(f"休息策略：每完成{CITIES_BEFORE_REST}个城市休息{REST_DURATION_MINUTES}分钟")
            
            for city_idx, city_info in enumerate(cities_to_crawl, 1):
                city_name = city_info['city']
                
                logger.info(f"\n{'='*60}")
                logger.info(f"正在爬取城市 [{city_idx}/{remaining_cities}]: {city_name}")
                logger.info(f"{'='*60}")
                
                # 爬取该城市的所有年份和关键词
                city_results = scraper.fetch_batch(
                    keywords=keywords,
                    cities=[city_name],
                    years=years,
                    use_multi_keyword=True
                )
                
                # 保存该城市的结果
                all_new_results.extend(city_results)
                
                # 实时保存到DataStore
                for result in city_results:
                    data_store.save_result(
                        keyword=result['keyword'],
                        city=result['city'],
                        year=result['year'],
                        daily_average=result.get('daily_average') or 0,
                        metadata={
                            'province': result.get('province', ''),
                            'city_code': result.get('city_code', ''),
                            'status': 'success' if result.get('daily_average') is not None else 'failed',
                            'error': result.get('error', '')
                        }
                    )
                
                cities_completed += 1
                cities_since_rest += 1
                
                # 保存进度
                logger.info(f"正在保存数据...")
                try:
                    csv_path = data_store.export_to_csv(f"{output_file}_progress.csv")
                    
                    # 统计当前进度
                    current_success = sum(1 for r in all_new_results if r.get('daily_average') is not None)
                    current_total = len(all_new_results)
                    progress_pct = cities_completed / remaining_cities * 100
                    
                    logger.info(f"✓ 数据已保存: {csv_path}")
                    logger.info(f"✓ 进度: {progress_pct:.1f}% ({cities_completed}/{remaining_cities} 城市)")
                    logger.info(f"✓ 数据点: {current_success}/{current_total} 成功")
                except Exception as e:
                    logger.error(f"✗ 保存数据失败: {e}")
                
                # 检查是否需要休息
                if cities_since_rest >= CITIES_BEFORE_REST and city_idx < remaining_cities:
                    # 休息前先合并并保存数据
                    logger.info("休息前保存合并数据...")
                    try:
                        merged_data = merge_results(existing_data, all_new_results, merged_output)
                        logger.info(f"✓ 合并数据已保存: {merged_output}")
                    except Exception as e:
                        logger.error(f"✗ 合并数据失败: {e}")
                    
                    # 休息
                    take_rest(REST_DURATION_MINUTES)
                    cities_since_rest = 0
                    
                    # 休息后重新验证凭证
                    logger.info("休息后重新验证凭证...")
                    if not scraper.validate_credentials():
                        logger.warning("凭证验证失败，尝试刷新会话...")
                        # 这里可以添加刷新会话的逻辑
            
            # 最终保存
            logger.info("\n所有城市爬取完成，正在保存最终数据...")
            csv_path = data_store.export_to_csv(f"{output_file}.csv")
            json_path = data_store.export_to_json(f"{output_file}.json")
            
            # 合并所有数据
            logger.info("合并新旧数据...")
            merged_data = merge_results(existing_data, all_new_results, merged_output)
            
            # 统计结果
            success_count = sum(1 for r in all_new_results if r.get('daily_average') is not None)
            fail_count = len(all_new_results) - success_count
            success_rate = success_count / len(all_new_results) * 100 if all_new_results else 0
            
            end_time = datetime.now()
            duration = end_time - start_time
            
            logger.info("=" * 80)
            logger.info("爬取完成")
            logger.info("=" * 80)
            logger.info(f"结束时间: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info(f"总耗时: {duration}")
            logger.info(f"本次爬取数据点: {len(all_new_results):,}")
            logger.info(f"成功: {success_count:,} ({success_rate:.1f}%)")
            logger.info(f"失败: {fail_count:,}")
            logger.info(f"输出文件:")
            logger.info(f"  - 新数据 CSV: {csv_path}")
            logger.info(f"  - 新数据 JSON: {json_path}")
            logger.info(f"  - 合并数据: {merged_output}")
            logger.info("=" * 80)
            
            # 统计合并后的零值情况
            zero_count = sum(1 for row in merged_data if float(row['daily_average']) == 0.0)
            logger.info(f"合并后零值记录: {zero_count} 条")
            
    except KeyboardInterrupt:
        logger.warning("\n用户中断爬取（Ctrl+C）")
        print("\n\n爬取已中断，正在保存已完成的数据...")
        try:
            csv_path = data_store.export_to_csv(f"{output_file}_interrupted.csv")
            logger.info(f"✓ 已保存 {len(all_new_results)} 条新数据: {csv_path}")
            
            # 合并数据
            merged_data = merge_results(existing_data, all_new_results, merged_output.replace('.csv', '_interrupted.csv'))
            logger.info(f"✓ 合并数据已保存")
            
            # 统计已完成的数据
            success_count = sum(1 for r in all_new_results if r.get('daily_average') is not None)
            logger.info(f"✓ 已完成: {cities_completed}/{remaining_cities} 个城市")
            logger.info(f"✓ 成功数据点: {success_count}/{len(all_new_results)}")
        except Exception as e:
            logger.error(f"✗ 保存数据失败: {e}")
    except Exception as e:
        logger.error(f"爬取过程中发生错误: {e}", exc_info=True)
        print(f"\n错误: {e}")
        # 尝试保存已完成的数据
        try:
            if all_new_results:
                csv_path = data_store.export_to_csv(f"{output_file}_error.csv")
                logger.info(f"✓ 已保存 {len(all_new_results)} 条新数据: {csv_path}")
                
                # 合并数据
                merge_results(existing_data, all_new_results, merged_output.replace('.csv', '_error.csv'))
        except Exception as e2:
            logger.error(f"✗ 保存数据失败: {e2}")


if __name__ == "__main__":
    main()
