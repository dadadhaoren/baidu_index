#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
按城市列表爬取百度指数数据

用于并行爬取：将剩余城市分成多个列表，在不同设备上同时运行。

使用方法:
    python scripts/production_crawl_by_city_list.py --city-list data/remaining_cities_part1.json
    python scripts/production_crawl_by_city_list.py --city-list data/remaining_cities_part2.json

参数:
    --city-list: 城市列表JSON文件路径
    --output: 输出文件路径（可选，默认自动生成）
    --delay: 请求间隔秒数（默认5秒）
    --rest-interval: 每多少个城市休息一次（默认30）
    --rest-duration: 休息时长分钟数（默认30）
"""

import argparse
import csv
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.browser_scraper import BrowserScraper
from src.city_code_manager import CityCodeManager
from src.config_manager import ConfigManager
from src.logger import setup_logger


# 爬取配置
KEYWORDS = ["人工智能", "机器人", "黑洞", "超级月亮", "日全食"]
YEARS = list(range(2011, 2023))  # 2011-2022


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='按城市列表爬取百度指数数据')
    parser.add_argument('--city-list', required=True, help='城市列表JSON文件路径')
    parser.add_argument('--output', help='输出文件路径（可选）')
    parser.add_argument('--delay', type=float, default=5.0, help='请求间隔秒数（默认5）')
    parser.add_argument('--rest-interval', type=int, default=30, help='每多少个城市休息一次（默认30）')
    parser.add_argument('--rest-duration', type=int, default=30, help='休息时长分钟数（默认30）')
    return parser.parse_args()


def load_city_list(filepath: str) -> list:
    """加载城市列表"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_existing_data(output_file: str) -> dict:
    """加载已有数据，用于断点续爬"""
    existing = {}
    if os.path.exists(output_file):
        with open(output_file, 'r', encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                key = (row['keyword'], row['city'], row['year'])
                existing[key] = row
    return existing


def save_data(output_file: str, data: list, mode: str = 'w'):
    """保存数据到CSV"""
    fieldnames = ['keyword', 'city', 'province', 'city_code', 'year', 
                  'daily_average', 'crawl_time', 'status', 'error_message']
    
    with open(output_file, mode, encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if mode == 'w':
            writer.writeheader()
        writer.writerows(data)


def crawl_city(scraper: BrowserScraper, city_manager: CityCodeManager, 
               city_name: str, delay: float) -> list:
    """爬取单个城市的所有数据"""
    results = []
    
    try:
        city_code = city_manager.get_city_code(city_name)
        city_info = city_manager.get_city_by_code(city_code)
        province = city_info['province'] if city_info else ''
    except Exception as e:
        logging.error(f"获取城市编码失败 {city_name}: {e}")
        return results
    
    for keyword in KEYWORDS:
        for year in YEARS:
            try:
                # 构建日期范围
                start_date = f"{year}0101"
                end_date = f"{year}1231"
                
                # 爬取数据
                data = scraper.get_index_data(keyword, city_code, start_date, end_date)
                
                # 计算日均值
                if data and len(data) > 0:
                    daily_avg = sum(data) / len(data)
                else:
                    daily_avg = 0.0
                
                results.append({
                    'keyword': keyword,
                    'city': city_name,
                    'province': province,
                    'city_code': city_code,
                    'year': year,
                    'daily_average': round(daily_avg, 1),
                    'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'status': 'success',
                    'error_message': ''
                })
                
                logging.info(f"  {keyword} {year}: {daily_avg:.1f}")
                
            except Exception as e:
                results.append({
                    'keyword': keyword,
                    'city': city_name,
                    'province': province,
                    'city_code': city_code,
                    'year': year,
                    'daily_average': 0.0,
                    'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'status': 'error',
                    'error_message': str(e)
                })
                logging.error(f"  {keyword} {year}: 错误 - {e}")
            
            # 请求间隔
            time.sleep(delay)
    
    return results


def main():
    args = parse_args()
    
    # 设置日志
    setup_logger()
    logger = logging.getLogger(__name__)
    
    # 加载城市列表
    city_list = load_city_list(args.city_list)
    logger.info(f"加载城市列表: {args.city_list}, 共 {len(city_list)} 个城市")
    
    # 生成输出文件名
    if args.output:
        output_file = args.output
    else:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        list_name = Path(args.city_list).stem
        output_file = f"output/crawl_{list_name}_{timestamp}.csv"
    
    # 确保输出目录存在
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    # 加载已有数据（断点续爬）
    existing_data = load_existing_data(output_file)
    logger.info(f"已有数据记录数: {len(existing_data)}")
    
    # 计算已完成的城市
    completed_cities = set()
    for key in existing_data:
        completed_cities.add(key[1])  # key[1] 是城市名
    
    # 过滤出需要爬取的城市
    cities_to_crawl = [c for c in city_list if c not in completed_cities]
    logger.info(f"需要爬取的城市数: {len(cities_to_crawl)}")
    
    if not cities_to_crawl:
        logger.info("所有城市已完成爬取！")
        return
    
    # 初始化
    config = ConfigManager()
    city_manager = CityCodeManager()
    
    # 初始化爬虫
    logger.info("初始化浏览器爬虫...")
    scraper = BrowserScraper(config, headless=True)
    
    try:
        # 登录
        logger.info("正在登录...")
        if not scraper.login():
            logger.error("登录失败！")
            return
        logger.info("登录成功！")
        
        # 如果是新文件，写入表头
        if not existing_data:
            save_data(output_file, [], 'w')
        
        # 开始爬取
        total_cities = len(cities_to_crawl)
        cities_crawled = 0
        
        for i, city_name in enumerate(cities_to_crawl):
            logger.info(f"\n[{i+1}/{total_cities}] 开始爬取: {city_name}")
            
            # 爬取城市数据
            city_data = crawl_city(scraper, city_manager, city_name, args.delay)
            
            # 追加保存
            if city_data:
                save_data(output_file, city_data, 'a')
                logger.info(f"  已保存 {len(city_data)} 条记录")
            
            cities_crawled += 1
            
            # 休息检查
            if cities_crawled > 0 and cities_crawled % args.rest_interval == 0:
                if i < total_cities - 1:  # 不是最后一个城市
                    logger.info(f"\n已完成 {cities_crawled} 个城市，休息 {args.rest_duration} 分钟...")
                    time.sleep(args.rest_duration * 60)
                    logger.info("休息结束，继续爬取...")
        
        logger.info(f"\n爬取完成！共处理 {cities_crawled} 个城市")
        logger.info(f"数据已保存到: {output_file}")
        
    except KeyboardInterrupt:
        logger.info("\n用户中断，数据已保存")
    except Exception as e:
        logger.error(f"爬取过程出错: {e}")
    finally:
        scraper.close()


if __name__ == '__main__':
    main()
