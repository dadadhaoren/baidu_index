#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
将数据从长格式转换为宽格式

将5个关键词从行转换为列，每个城市-年份组合一行

使用方法:
    python scripts/pivot_data.py
"""

import csv
import sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict


def load_and_pivot_data(input_file):
    """加载数据并转换为宽格式"""
    # 使用字典存储数据：{(city, city_code, year): {keyword: daily_average}}
    data_dict = defaultdict(dict)
    
    print("加载数据...")
    with open(input_file, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            city = row['city']
            city_code = row['city_code']
            year = row['year']
            keyword = row['keyword']
            daily_average = row['daily_average']
            
            key = (city, city_code, year)
            data_dict[key][keyword] = daily_average
    
    print(f"✓ 加载完成，共 {len(data_dict)} 个城市-年份组合")
    
    # 转换为列表格式
    pivoted_data = []
    for (city, city_code, year), keywords_data in data_dict.items():
        row = {
            'city': city,
            'city_code': city_code,
            'year': year,
            '人工智能': keywords_data.get('人工智能', '0'),
            '机器人': keywords_data.get('机器人', '0'),
            '黑洞': keywords_data.get('黑洞', '0'),
            '超级月亮': keywords_data.get('超级月亮', '0'),
            '日全食': keywords_data.get('日全食', '0')
        }
        pivoted_data.append(row)
    
    # 按城市、年份排序
    pivoted_data.sort(key=lambda x: (x['city'], x['year']))
    
    return pivoted_data


def save_pivoted_data(data, output_file):
    """保存宽格式数据"""
    fieldnames = ['city', 'city_code', 'year', '人工智能', '机器人', '黑洞', '超级月亮', '日全食']
    
    with open(output_file, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)
    
    print(f"\n✓ 宽格式数据已保存: {output_file}")
    print(f"  总行数: {len(data)}")


def generate_statistics(data):
    """生成统计报告"""
    total_rows = len(data)
    
    # 统计城市数
    cities = set(row['city'] for row in data)
    
    # 统计年份数
    years = set(row['year'] for row in data)
    
    # 统计每个关键词的非零值数量
    keyword_stats = {
        '人工智能': 0,
        '机器人': 0,
        '黑洞': 0,
        '超级月亮': 0,
        '日全食': 0
    }
    
    for row in data:
        for keyword in keyword_stats.keys():
            if float(row[keyword]) > 0:
                keyword_stats[keyword] += 1
    
    print("\n" + "=" * 80)
    print("宽格式数据统计")
    print("=" * 80)
    print(f"总行数: {total_rows:,} (每行代表一个城市-年份组合)")
    print(f"城市数: {len(cities)}")
    print(f"年份数: {len(years)}")
    print(f"\n各关键词成功记录数:")
    for keyword, count in keyword_stats.items():
        percentage = count / total_rows * 100
        print(f"  - {keyword}: {count:,} ({percentage:.1f}%)")
    print("=" * 80)


def main():
    """主函数"""
    # 输入输出文件路径
    input_file = Path(r"C:\Users\10923\Desktop\baidu_index\output\complete_all_data_20260118_005928.csv")
    
    print("=" * 80)
    print("数据格式转换：长格式 → 宽格式")
    print("=" * 80)
    print(f"输入文件: {input_file.name}")
    
    # 检查文件是否存在
    if not input_file.exists():
        print(f"\n错误: 文件不存在: {input_file}")
        return
    
    # 加载并转换数据
    pivoted_data = load_and_pivot_data(input_file)
    
    # 生成输出文件名
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = input_file.parent / f"wide_format_data_{timestamp}.csv"
    
    # 保存数据
    save_pivoted_data(pivoted_data, output_file)
    
    # 生成统计报告
    generate_statistics(pivoted_data)
    
    print("\n" + "=" * 80)
    print("转换完成!")
    print("=" * 80)
    print(f"输出文件: {output_file}")
    print("\n数据格式说明:")
    print("  - 每行代表一个城市在某一年的数据")
    print("  - 5个关键词的日均值分别在5列中")
    print("  - 字段: city, city_code, year, 人工智能, 机器人, 黑洞, 超级月亮, 日全食")


if __name__ == '__main__':
    main()
