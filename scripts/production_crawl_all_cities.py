"""生产环境爬取脚本 - 全国所有城市

爬取5个关键词在全国362个城市2011-2022年的百度指数数据

任务规模：
- 5个关键词 × 362个城市 × 12年 = 21,720个数据点
- 实际请求次数：362城市 × 12年 = 4,344次（多关键词并行）
- 预计耗时：约3.6小时（3秒延迟）
"""

import sys
import logging
from datetime import datetime
from pathlib import Path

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


def main():
    """主函数"""
    # 爬取参数
    keywords = ["人工智能", "机器人", "黑洞", "超级月亮", "日全食"]
    years = list(range(2011, 2023))  # 2011-2022
    
    # 生成输出文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"production_all_cities_{timestamp}"
    
    logger.info("=" * 80)
    logger.info("开始生产环境爬取")
    logger.info("=" * 80)
    logger.info(f"关键词: {keywords}")
    logger.info(f"年份范围: {years[0]}-{years[-1]} ({len(years)}年)")
    logger.info(f"输出文件: {output_file}")
    
    # 获取城市信息
    city_manager = CityCodeManager()
    all_cities = city_manager.get_all_cities()
    city_names = [city['city'] for city in all_cities]
    logger.info(f"城市数量: {len(city_names)}")
    
    # 计算任务量
    total_data_points = len(keywords) * len(city_names) * len(years)
    total_requests = len(city_names) * len(years)
    estimated_hours = total_requests * 3 / 3600
    
    logger.info(f"总数据点: {total_data_points:,}")
    logger.info(f"总请求数: {total_requests:,}")
    logger.info(f"预计耗时: {estimated_hours:.1f}小时")
    logger.info("=" * 80)
    
    # 确认开始
    print("\n" + "=" * 80)
    print("准备开始大规模爬取，请确认：")
    print(f"  - 关键词: {', '.join(keywords)}")
    print(f"  - 城市数: {len(city_names)}")
    print(f"  - 年份: {years[0]}-{years[-1]}")
    print(f"  - 数据点: {total_data_points:,}")
    print(f"  - 预计时间: {estimated_hours:.1f}小时")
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
    all_results = []
    cities_completed = 0
    
    try:
        with BrowserScraper(headless=True) as scraper:
            # 验证凭证
            logger.info("验证登录凭证...")
            if not scraper.validate_credentials():
                logger.error("凭证验证失败，请检查credentials.yaml")
                return
            logger.info("凭证验证成功")
            
            # 分批爬取：每次处理一个城市的所有年份和关键词
            logger.info("开始批量爬取（每个城市实时保存模式）...")
            logger.info(f"保存策略：每完成1个城市立即保存")
            
            for city_idx, city_name in enumerate(city_names, 1):
                logger.info(f"\n{'='*60}")
                logger.info(f"正在爬取城市 [{city_idx}/{len(city_names)}]: {city_name}")
                logger.info(f"{'='*60}")
                
                # 爬取该城市的所有年份和关键词
                city_results = scraper.fetch_batch(
                    keywords=keywords,
                    cities=[city_name],  # 单个城市
                    years=years,
                    use_multi_keyword=True
                )
                
                # 保存该城市的结果到内存
                all_results.extend(city_results)
                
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
                
                # 每个城市完成后立即保存
                logger.info(f"正在保存数据...")
                try:
                    csv_path = data_store.export_to_csv(f"{output_file}_progress.csv")
                    
                    # 统计当前进度
                    current_success = sum(1 for r in all_results if r.get('daily_average') is not None)
                    current_total = len(all_results)
                    progress_pct = cities_completed / len(city_names) * 100
                    
                    logger.info(f"✓ 数据已保存: {csv_path}")
                    logger.info(f"✓ 进度: {progress_pct:.1f}% ({cities_completed}/{len(city_names)} 城市)")
                    logger.info(f"✓ 数据点: {current_success}/{current_total} 成功")
                except Exception as e:
                    logger.error(f"✗ 保存数据失败: {e}")
            
            # 最终保存
            logger.info("\n所有城市爬取完成，正在保存最终数据...")
            csv_path = data_store.export_to_csv(f"{output_file}.csv")
            json_path = data_store.export_to_json(f"{output_file}.json")
            excel_path = data_store.export_to_excel(f"{output_file}.xlsx")
            
            # 统计结果
            success_count = sum(1 for r in all_results if r.get('daily_average') is not None)
            fail_count = len(all_results) - success_count
            success_rate = success_count / len(all_results) * 100 if all_results else 0
            
            end_time = datetime.now()
            duration = end_time - start_time
            
            logger.info("=" * 80)
            logger.info("爬取完成")
            logger.info("=" * 80)
            logger.info(f"结束时间: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info(f"总耗时: {duration}")
            logger.info(f"总数据点: {len(all_results):,}")
            logger.info(f"成功: {success_count:,} ({success_rate:.1f}%)")
            logger.info(f"失败: {fail_count:,}")
            logger.info(f"输出文件:")
            logger.info(f"  - CSV: {csv_path}")
            logger.info(f"  - JSON: {json_path}")
            logger.info(f"  - Excel: {excel_path}")
            logger.info("=" * 80)
            
    except KeyboardInterrupt:
        logger.warning("\n用户中断爬取（Ctrl+C）")
        print("\n\n爬取已中断，正在保存已完成的数据...")
        try:
            csv_path = data_store.export_to_csv(f"{output_file}_interrupted.csv")
            logger.info(f"✓ 已保存 {len(all_results)} 条数据: {csv_path}")
            
            # 统计已完成的数据
            success_count = sum(1 for r in all_results if r.get('daily_average') is not None)
            logger.info(f"✓ 已完成: {cities_completed}/{len(city_names)} 个城市")
            logger.info(f"✓ 成功数据点: {success_count}/{len(all_results)}")
        except Exception as e:
            logger.error(f"✗ 保存数据失败: {e}")
    except Exception as e:
        logger.error(f"爬取过程中发生错误: {e}", exc_info=True)
        print(f"\n错误: {e}")
        # 尝试保存已完成的数据
        try:
            if all_results:
                csv_path = data_store.export_to_csv(f"{output_file}_error.csv")
                logger.info(f"✓ 已保存 {len(all_results)} 条数据: {csv_path}")
        except Exception as e2:
            logger.error(f"✗ 保存数据失败: {e2}")


if __name__ == "__main__":
    main()



if __name__ == "__main__":
    main()
