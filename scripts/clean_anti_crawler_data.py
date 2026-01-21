#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
清理反爬数据 - 移除值为12的异常数据

当触发反爬机制时，百度指数会返回默认值12。
这个脚本会：
1. 读取CSV文件
2. 找出所有daily_average=12的记录
3. 分析这些记录是否是反爬导致的（连续多个城市都是12）
4. 移除这些异常数据
5. 保存清理后的数据
"""

import sys
import pandas as pd
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))


def analyze_data(df):
    """分析数据，找出反爬开始的位置"""
    print("\n" + "=" * 80)
    print("数据分析")
    print("=" * 80)
    
    # 按城市分组，统计每个城市的数据
    city_stats = df.groupby('city').agg({
        'daily_average': ['count', 'mean', 'min', 'max']
    }).round(2)
    
    print(f"\n总城市数: {len(city_stats)}")
    print(f"总数据点: {len(df)}")
    
    # 找出所有值都是12的城市
    cities_all_12 = []
    for city in df['city'].unique():
        city_data = df[df['city'] == city]
        if (city_data['daily_average'] == 12.0).all():
            cities_all_12.append(city)
    
    if cities_all_12:
        print(f"\n⚠️ 发现 {len(cities_all_12)} 个城市的所有数据都是12（可能是反爬）:")
        print(f"   第一个异常城市: {cities_all_12[0]}")
        print(f"   最后一个异常城市: {cities_all_12[-1]}")
        
        # 找出第一个异常城市在原数据中的位置
        first_bad_city = cities_all_12[0]
        all_cities = df['city'].unique()
        first_bad_index = list(all_cities).index(first_bad_city)
        
        print(f"\n   反爬开始位置: 第 {first_bad_index + 1} 个城市")
        print(f"   正常数据城市数: {first_bad_index}")
        print(f"   异常数据城市数: {len(cities_all_12)}")
        
        return first_bad_city, cities_all_12
    else:
        print("\n✓ 未发现明显的反爬数据（没有城市的所有值都是12）")
        return None, []


def clean_data(input_file, output_file=None):
    """清理数据"""
    print("=" * 80)
    print("清理反爬数据")
    print("=" * 80)
    print(f"输入文件: {input_file}")
    
    # 读取数据
    df = pd.read_csv(input_file)
    print(f"原始数据: {len(df)} 条记录, {len(df['city'].unique())} 个城市")
    
    # 分析数据
    first_bad_city, bad_cities = analyze_data(df)
    
    if not bad_cities:
        print("\n✓ 数据正常，无需清理")
        return
    
    # 询问用户是否清理
    print("\n" + "=" * 80)
    print("清理选项")
    print("=" * 80)
    print(f"将移除 {len(bad_cities)} 个城市的数据（共 {len(df[df['city'].isin(bad_cities)])} 条记录）")
    
    response = input("\n是否继续清理？(yes/no): ").strip().lower()
    if response not in ['yes', 'y', '是']:
        print("已取消")
        return
    
    # 清理数据
    df_clean = df[~df['city'].isin(bad_cities)]
    
    print(f"\n清理后数据: {len(df_clean)} 条记录, {len(df_clean['city'].unique())} 个城市")
    print(f"移除了: {len(df) - len(df_clean)} 条记录")
    
    # 保存清理后的数据
    if output_file is None:
        # 生成输出文件名
        input_path = Path(input_file)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = input_path.parent / f"{input_path.stem}_cleaned_{timestamp}.csv"
    
    df_clean.to_csv(output_file, index=False, encoding='utf-8-sig')
    print(f"\n✓ 清理后的数据已保存: {output_file}")
    
    # 显示统计信息
    print("\n" + "=" * 80)
    print("清理后数据统计")
    print("=" * 80)
    
    # 按城市统计
    city_stats = df_clean.groupby('city')['daily_average'].agg(['count', 'mean', 'min', 'max']).round(2)
    print(f"\n城市数: {len(city_stats)}")
    print(f"数据点: {len(df_clean)}")
    print(f"\n前5个城市的数据:")
    print(city_stats.head())
    print(f"\n后5个城市的数据:")
    print(city_stats.tail())


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='清理反爬数据')
    parser.add_argument('input_file', help='输入CSV文件路径')
    parser.add_argument('-o', '--output', help='输出CSV文件路径（可选）')
    
    args = parser.parse_args()
    
    clean_data(args.input_file, args.output)


if __name__ == "__main__":
    main()
