#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
按城市列表爬取百度指数数据

用于并行爬取：将剩余城市分成多个列表，在不同设备上同时运行。

使用方法:
    python scripts/production_crawl_by_city_list.py --city-list data/remaining_cities_part1.json
    python scripts/production_crawl_by_city_list.py --city-list data/remaining_cities_part2.json
"""

import argparse
import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.browser_scraper import BrowserScraper
from src.data_store import DataStore

# 配置日志
logs_dir = project_root / 'logs'
logs_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(logs_dir / 'crawl_by_city_list.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# 爬取配置
KEYWORDS = ["人工智能", "机器人", "黑洞", "超级月亮", "日全食"]
YEARS = list(range(2011, 2023))  # 2011-2022


def parse_args():
    parser = argparse.ArgumentParser(description='按城市列表爬取百度指数数据')
    parser.add_argument('--city-list', required=True, help='城市列表JSON文件路径')
    parser.add_argument('--output', help='输出文件名')
    parser.add_argument('--rest-interval', type=int, default=30, help='每隔多少个城市休息')
    parser.add_argument('--rest-duration', type=int, default=30, help='休息时长(分钟)')
    return parser.parse_args()


def main():
    args = parse_args()
    
    # 加载城市列表
    with open(args.city_list, 'r', encoding='utf-8') as f:
        city_list = json.load(f)
    
    logger.info(f"加载城市列表: {args.city_list}, 共 {len(city_list)} 个城市")
    
    # 确保output目录存在
    output_dir = project_root / 'output'
    output_dir.mkdir(exist_ok=True)
    
    # 生成输出文件名
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    list_name = Path(args.city_list).stem
    output_file = args.output or f"output/crawl_{list_name}_{timestamp}"
    output_file = output_file.replace('.csv', '')
    
    # 初始化数据存储
    data_store = DataStore()
    all_results = []
    cities_completed = 0
    
    try:
        # 使用上下文管理器启动浏览器
        with BrowserScraper(headless=True) as scraper:
            # 验证凭证
            logger.info("验证凭证...")
            if not scraper.validate_credentials():
                logger.error("凭证验证失败，请检查credentials.yaml")
                return
            logger.info("凭证验证成功")
            
            total = len(city_list)
            for idx, city in enumerate(city_list, 1):
                logger.info(f"[{idx}/{total}] 正在爬取: {city}")
                
                # 爬取该城市的所有年份和关键词
                results = scraper.fetch_batch(
                    keywords=KEYWORDS,
                    cities=[city],
                    years=YEARS,
                    use_multi_keyword=True
                )
                
                # 保存结果
                all_results.extend(results)
                for r in results:
                    data_store.save_result(
                        keyword=r['keyword'],
                        city=r['city'],
                        year=r['year'],
                        daily_average=r.get('daily_average') or 0,
                        metadata={
                            'province': r.get('province', ''),
                            'city_code': r.get('city_code', ''),
                            'status': 'success' if r.get('daily_average') else 'failed'
                        }
                    )
                
                cities_completed += 1
                
                # 每个城市完成后立即保存
                data_store.export_to_csv(f"{output_file}_progress.csv")
                logger.info(f"进度: {cities_completed}/{total}")
                
                # 定期休息
                if cities_completed % args.rest_interval == 0 and idx < total:
                    logger.info(f"休息 {args.rest_duration} 分钟...")
                    time.sleep(args.rest_duration * 60
            # 最终保存
            data_store.export_to_csv(f"{output_file}.csv")
            logger.info(f"爬取完成! 共 {len(all_results)} 条数据")
            
    except KeyboardInterrupt:
        logger.warning("用户中断 (Ctrl+C)")
        if all_results:
            data_store.export_to_csv(f"{output_file}_interrupted.csv")
            logger.info(f"已保存 {len(all_results)} 条数据")
    except Exception as e:
        logger.error(f"爬取出错: {e}", exc_info=True)
        if all_results:
            data_store.export_to_csv(f"{output_file}_error.csv")
            logger.info(f"已保存 {len(all_results)} 条数据")


if __name__ == '__main__':
    main()
