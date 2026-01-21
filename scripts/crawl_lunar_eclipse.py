#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
爬取"月食"关键词的百度指数数据

任务规模：
- 1个关键词（月食）× 362个城市 × 12年（2011-2022）= 4,344个数据点
- 预计耗时：约2-3小时（使用Vue优化后）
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
from src.logger import setup_logging
from src.error_handler import ScraperError


def main():
    """主函数"""
    # 设置日志
    setup_logging(log_level="INFO", log_file="logs/crawl_lunar_eclipse.log")
    logger = logging.getLogger(__name__)
    
    # 爬取参数
    keyword = "月食"  # 单个关键词
    years = list(range(2011, 2023))  # 2011-2022 (百度指数从2011年开始)
    
    # 生成输出文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"lunar_eclipse_{timestamp}"
    
    logger.info("=" * 80)
    logger.info("开始爬取\"月食\"关键词数据")
    logger.info("=" * 80)
    logger.info(f"关键词: {keyword}")
    logger.info(f"年份范围: {years[0]}-{years[-1]} ({len(years)}年)")
    logger.info(f"输出文件: {output_file}")
    
    # 获取城市信息
    city_manager = CityCodeManager()
    all_cities = city_manager.get_all_cities()
    city_names = [city['city'] for city in all_cities]
    logger.info(f"城市数量: {len(city_names)}")
    
    # 计算任务量
    total_data_points = len(city_names) * len(years)
    estimated_hours = total_data_points * 3 / 3600  # 旧估算
    estimated_hours_optimized = total_data_points * 0.6 / 3600  # Vue优化后估算
    
    logger.info(f"总数据点: {total_data_points:,}")
    logger.info(f"预计耗时（优化前）: {estimated_hours:.1f}小时")
    logger.info(f"预计耗时（优化后）: {estimated_hours_optimized:.1f}小时 ⚡")
    logger.info("=" * 80)
    
    # 确认开始
    print("\n" + "=" * 80)
    print("准备开始爬取\"月食\"关键词数据，请确认：")
    print(f"  - 关键词: {keyword}")
    print(f"  - 城市数: {len(city_names)}")
    print(f"  - 年份: {years[0]}-{years[-1]} ({len(years)}年)")
    print(f"  - 数据点: {total_data_points:,}")
    print(f"  - 预计时间: {estimated_hours_optimized:.1f}小时 (Vue优化)")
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
    save_interval = 10  # 每10个城市保存一次
    
    try:
        with BrowserScraper(headless=True) as scraper:
            # 验证凭证
            logger.info("验证登录凭证...")
            if not scraper.validate_credentials():
                logger.error("凭证验证失败，请检查credentials.yaml")
                return
            logger.info("凭证验证成功")
            
            # 分批爬取：每次处理一个城市的所有年份
            logger.info(f"开始批量爬取（每{save_interval}个城市保存一次）...")
            
            for city_idx, city_name in enumerate(city_names, 1):
                logger.info(f"\n{'='*60}")
                logger.info(f"正在爬取城市 [{city_idx}/{len(city_names)}]: {city_name}")
                logger.info(f"{'='*60}")
                
                # 获取城市信息
                try:
                    if city_name == "全国":
                        city_code = "0"
                        province = ""
                    else:
                        city_code = city_manager.get_city_code(city_name)
                        city_info = city_manager.get_city_by_code(city_code)
                        province = city_info.get('province', '') if city_info else ''
                except Exception as e:
                    logger.error(f"获取城市信息失败: {city_name}, {e}")
                    continue
                
                try:
                    # 爬取该城市的所有年份
                    # 使用多关键词方法（即使只有1个关键词）以确保正确选择地区
                    logger.info(f"第一年 - 调用fetch_multiple_keywords_annual_average")
                    city_results = scraper.fetch_multiple_keywords_annual_average(
                        keywords=[keyword],
                        city_code=city_code,
                        year=years[0],  # 先爬第一年
                        city_name=city_name,
                        province_name=province
                    )
                    
                    # 保存第一年的结果
                    result = {
                        'keyword': keyword,
                        'city': city_name,
                        'city_code': city_code,
                        'province': province,
                        'year': years[0],
                        'daily_average': city_results.get(keyword, 0.0)
                    }
                    all_results.append(result)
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
                    logger.info(f"第一年结果: {city_name} {years[0]} = {result['daily_average']}")
                    
                    # 然后切换年份爬取剩余年份（在同一页面上）
                    for year in years[1:]:
                        logger.info(f"切换年份 - 调用_switch_year_and_extract: {year}")
                        year_results = scraper._switch_year_and_extract([keyword], year)
                        result = {
                            'keyword': keyword,
                            'city': city_name,
                            'city_code': city_code,
                            'province': province,
                            'year': year,
                            'daily_average': year_results.get(keyword, 0.0)
                        }
                        all_results.append(result)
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
                        logger.info(f"年份结果: {city_name} {year} = {result['daily_average']}")
                    
                    cities_completed += 1
                    
                except ScraperError as e:
                    # 检测到反爬机制
                    logger.error(f"❌ 检测到反爬机制: {e}")
                    logger.error(f"❌ 已完成 {cities_completed} 个城市，正在保存数据...")
                    
                    # 保存已完成的数据
                    try:
                        csv_path = data_store.export_to_csv(f"{output_file}_anti_crawler.csv")
                        logger.error(f"✓ 数据已保存: {csv_path}")
                        logger.error(f"✓ 已完成: {cities_completed}/{len(city_names)} 个城市")
                        logger.error(f"✓ 成功数据点: {len(all_results)}")
                        logger.error("")
                        logger.error("⚠️ 建议操作：")
                        logger.error("  1. 等待一段时间（建议30分钟以上）")
                        logger.error("  2. 更新 credentials.yaml 中的 Cookie")
                        logger.error("  3. 重新运行脚本继续爬取")
                    except Exception as save_error:
                        logger.error(f"✗ 保存数据失败: {save_error}")
                    
                    # 抛出异常，终止爬取
                    raise
                
                # 每N个城市保存一次
                if cities_completed % save_interval == 0 or city_idx == len(city_names):
                    logger.info(f"正在保存数据...")
                    try:
                        csv_path = data_store.export_to_csv(f"{output_file}_progress.csv")
                        
                        # 统计当前进度
                        current_success = sum(1 for r in all_results if r.get('daily_average') is not None)
                        current_total = len(all_results)
                        progress_pct = cities_completed / len(city_names) * 100
                        
                        # 计算实际耗时和预估剩余时间
                        elapsed = datetime.now() - start_time
                        avg_time_per_city = elapsed.total_seconds() / cities_completed
                        remaining_cities = len(city_names) - cities_completed
                        estimated_remaining = remaining_cities * avg_time_per_city / 3600
                        
                        logger.info(f"✓ 数据已保存: {csv_path}")
                        logger.info(f"✓ 进度: {progress_pct:.1f}% ({cities_completed}/{len(city_names)} 城市)")
                        logger.info(f"✓ 数据点: {current_success}/{current_total} 成功 ({current_success/current_total*100:.1f}%)")
                        logger.info(f"✓ 已耗时: {elapsed}")
                        logger.info(f"✓ 预计剩余: {estimated_remaining:.1f}小时")
                    except Exception as e:
                        logger.error(f"✗ 保存数据失败: {e}")
            
            # 最终保存
            logger.info("\n所有城市爬取完成，正在保存最终数据...")
            csv_path = data_store.export_to_csv(f"{output_file}.csv")
            json_path = data_store.export_to_json(f"{output_file}.json")
            
            # 统计结果
            success_count = sum(1 for r in all_results if r.get('daily_average') is not None)
            fail_count = len(all_results) - success_count
            success_rate = success_count / len(all_results) * 100 if all_results else 0
            
            end_time = datetime.now()
            duration = end_time - start_time
            
            logger.info("=" * 80)
            logger.info("爬取完成！")
            logger.info("=" * 80)
            logger.info(f"关键词: {keyword}")
            logger.info(f"结束时间: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info(f"总耗时: {duration}")
            logger.info(f"总数据点: {len(all_results):,}")
            logger.info(f"成功: {success_count:,} ({success_rate:.1f}%)")
            logger.info(f"失败: {fail_count:,}")
            logger.info(f"平均速度: {duration.total_seconds()/len(all_results):.2f}秒/数据点")
            logger.info(f"输出文件:")
            logger.info(f"  - CSV: {csv_path}")
            logger.info(f"  - JSON: {json_path}")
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
