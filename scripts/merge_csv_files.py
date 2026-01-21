#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
合并多个CSV文件，去重并生成最终数据集

使用方法:
    python scripts/merge_csv_files.py
"""

import csv
import sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def load_csv_data(csv_file):
    """加载CSV文件数据"""
    data = []
    try:
        with open(csv_file, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                data.append(row)
        print(f"✓ 加载 {csv_file.name}: {len(data)} 条记录")
        return data
    except Exception as e:
        print(f"✗ 加载 {csv_file.name} 失败: {e}")
        return []


def merge_data(all_data):
    """合并数据，去重并保留最新的记录
    
    去重规则：
    - 键：(keyword, city, year)
    - 优先级：非零值 > 零值，最新时间 > 旧时间
    """
    merged = {}
    
    for row in all_data:
        key = (row['keyword'], row['city'], row['year'])
        daily_avg = float(row.get('daily_average', 0))
        
        if key not in merged:
            # 新记录，直接添加
            merged[key] = row
        else:
            # 已存在，比较优先级
            existing_avg = float(merged[key].get('daily_average', 0))
            
            # 优先保留非零值
            if daily_avg > 0 and existing_avg == 0:
                merged[key] = row
            elif daily_avg == 0 and existing_avg > 0:
                # 保留现有的非零值
                pass
            else:
                # 都是零值或都是非零值，保留最新的
                existing_time = merged[key].get('crawl_time', '')
                new_time = row.get('crawl_time', '')
                if new_time > existing_time:
                    merged[key] = row
    
    return list(merged.values())


def save_merged_data(data, output_file):
    """保存合并后的数据"""
    fieldnames = ['keyword', 'city', 'province', 'city_code', 'year',
                  'daily_average', 'crawl_time', 'status', 'error_message']
    
    # 确保所有记录都有这些字段
    for row in data:
        for field in fieldnames:
            if field not in row:
                row[field] = ''
    
    # 按城市、年份、关键词排序
    data.sort(key=lambda x: (x['city'], x['year'], x['keyword']))
    
    with open(output_file, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)
    
    print(f"\n✓ 合并数据已保存: {output_file}")
    print(f"  总记录数: {len(data)}")


def generate_statistics(data):
    """生成统计报告"""
    total = len(data)
    
    # 统计成功/失败
    success = sum(1 for row in data if float(row.get('daily_average', 0)) > 0)
    zero = sum(1 for row in data if float(row.get('daily_average', 0)) == 0)
    
    # 统计城市数
    cities = set(row['city'] for row in data)
    
    # 统计关键词数
    keywords = set(row['keyword'] for row in data)
    
    # 统计年份数
    years = set(row['year'] for row in data)
    
    # 按城市统计
    city_stats = defaultdict(lambda: {'total': 0, 'success': 0, 'zero': 0})
    for row in data:
        city = row['city']
        city_stats[city]['total'] += 1
        if float(row.get('daily_average', 0)) > 0:
            city_stats[city]['success'] += 1
        else:
            city_stats[city]['zero'] += 1
    
    # 找出完全失败的城市（60条全为0）
    failed_cities = [city for city, stats in city_stats.items() 
                     if stats['zero'] == 60 and stats['success'] == 0]
    
    # 找出部分失败的城市
    partial_failed_cities = [city for city, stats in city_stats.items() 
                            if stats['zero'] > 0 and stats['success'] > 0]
    
    print("\n" + "=" * 80)
    print("数据统计报告")
    print("=" * 80)
    print(f"总记录数: {total:,}")
    print(f"成功记录: {success:,} ({success/total*100:.1f}%)")
    print(f"零值记录: {zero:,} ({zero/total*100:.1f}%)")
    print(f"\n城市数: {len(cities)}")
    print(f"关键词数: {len(keywords)}")
    print(f"年份数: {len(years)}")
    print(f"\n完全失败的城市: {len(failed_cities)} 个")
    if failed_cities:
        print(f"  {', '.join(failed_cities[:10])}")
        if len(failed_cities) > 10:
            print(f"  ... 还有 {len(failed_cities) - 10} 个")
    
    print(f"\n部分失败的城市: {len(partial_failed_cities)} 个")
    if partial_failed_cities:
        print(f"  {', '.join(partial_failed_cities[:10])}")
        if len(partial_failed_cities) > 10:
            print(f"  ... 还有 {len(partial_failed_cities) - 10} 个")
    
    print("=" * 80)
    
    return {
        'total': total,
        'success': success,
        'zero': zero,
        'cities': len(cities),
        'keywords': len(keywords),
        'years': len(years),
        'failed_cities': failed_cities,
        'partial_failed_cities': partial_failed_cities
    }


def main():
    """主函数"""
    print("=" * 80)
    print("合并CSV文件")
    print("=" * 80)
    
    # 输入目录
    input_dir = project_root / 'output' / '汇总'
    
    if not input_dir.exists():
        print(f"错误: 目录不存在: {input_dir}")
        return
    
    # 查找所有CSV文件
    csv_files = list(input_dir.glob('*.csv'))
    
    if not csv_files:
        print(f"错误: 在 {input_dir} 中没有找到CSV文件")
        return
    
    print(f"\n找到 {len(csv_files)} 个CSV文件:")
    for f in csv_files:
        print(f"  - {f.name}")
    
    # 加载所有数据
    print("\n加载数据...")
    all_data = []
    for csv_file in csv_files:
        data = load_csv_data(csv_file)
        all_data.extend(data)
    
    print(f"\n加载完成，共 {len(all_data)} 条原始记录")
    
    # 合并数据
    print("\n合并数据（去重）...")
    merged_data = merge_data(all_data)
    print(f"合并后: {len(merged_data)} 条记录")
    print(f"去重: {len(all_data) - len(merged_data)} 条重复记录")
    
    # 生成输出文件名
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = project_root / 'output' / f'merged_all_data_{timestamp}.csv'
    
    # 保存合并数据
    save_merged_data(merged_data, output_file)
    
    # 生成统计报告
    stats = generate_statistics(merged_data)
    
    # 保存统计报告
    report_file = project_root / 'output' / f'merge_report_{timestamp}.txt'
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write("数据合并统计报告\n")
        f.write("=" * 80 + "\n")
        f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"总记录数: {stats['total']:,}\n")
        f.write(f"成功记录: {stats['success']:,} ({stats['success']/stats['total']*100:.1f}%)\n")
        f.write(f"零值记录: {stats['zero']:,} ({stats['zero']/stats['total']*100:.1f}%)\n\n")
        f.write(f"城市数: {stats['cities']}\n")
        f.write(f"关键词数: {stats['keywords']}\n")
        f.write(f"年份数: {stats['years']}\n\n")
        f.write(f"完全失败的城市 ({len(stats['failed_cities'])} 个):\n")
        for city in stats['failed_cities']:
            f.write(f"  - {city}\n")
        f.write(f"\n部分失败的城市 ({len(stats['partial_failed_cities'])} 个):\n")
        for city in stats['partial_failed_cities']:
            f.write(f"  - {city}\n")
    
    print(f"✓ 统计报告已保存: {report_file}")
    
    print("\n" + "=" * 80)
    print("合并完成!")
    print("=" * 80)
    print(f"输出文件: {output_file}")
    print(f"统计报告: {report_file}")


if __name__ == '__main__':
    main()
