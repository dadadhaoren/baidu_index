"""浏览器爬虫使用示例

演示如何使用BrowserScraper获取百度指数数据。
"""

import sys
sys.path.insert(0, '.')

from src.browser_scraper import BrowserScraper
from src.data_store import DataStore


def example_single_query():
    """示例1: 单次查询"""
    print("\n" + "=" * 60)
    print("示例1: 单次查询 - 获取'旅游'关键词2024年全国日均值")
    print("=" * 60)
    
    with BrowserScraper() as scraper:
        result = scraper.fetch_by_city_name("旅游", "全国", 2024)
        
        print(f"关键词: {result['keyword']}")
        print(f"地区: {result['city']}")
        print(f"年份: {result['year']}")
        print(f"整体日均值: {result['daily_average']}")


def example_city_query():
    """示例2: 城市查询"""
    print("\n" + "=" * 60)
    print("示例2: 城市查询 - 获取'美食'关键词在广州的日均值")
    print("=" * 60)
    
    with BrowserScraper() as scraper:
        result = scraper.fetch_by_city_name("美食", "广州", 2024)
        
        print(f"关键词: {result['keyword']}")
        print(f"城市: {result['city']} ({result['province']})")
        print(f"城市编码: {result['city_code']}")
        print(f"年份: {result['year']}")
        print(f"整体日均值: {result['daily_average']}")


def example_multiple_years():
    """示例3: 多年份查询"""
    print("\n" + "=" * 60)
    print("示例3: 多年份查询 - 获取'旅游'关键词2022-2024年数据")
    print("=" * 60)
    
    with BrowserScraper() as scraper:
        results = scraper.fetch_multiple_years("旅游", "0", [2022, 2023, 2024])
        
        print(f"\n{'年份':<10}{'日均值':<15}")
        print("-" * 25)
        for r in results:
            avg = r['daily_average'] if r['daily_average'] else 'N/A'
            print(f"{r['year']:<10}{avg:<15}")


def example_batch_with_export():
    """示例4: 批量查询并导出"""
    print("\n" + "=" * 60)
    print("示例4: 批量查询并导出到CSV")
    print("=" * 60)
    
    with BrowserScraper() as scraper:
        # 批量查询
        results = scraper.fetch_batch(
            keywords=["旅游"],
            cities=["全国", "广州"],
            years=[2023, 2024]
        )
        
        # 保存到DataStore
        store = DataStore()
        for r in results:
            store.save_result(
                keyword=r['keyword'],
                city=r['city'],
                year=r['year'],
                daily_average=r['daily_average'] or 0,
                metadata={
                    'province': r.get('province', ''),
                    'city_code': r.get('city_code', ''),
                    'status': 'success' if r['daily_average'] else 'failed'
                }
            )
        
        # 导出为CSV
        csv_path = store.export_to_csv('baidu_index_results.csv')
        print(f"\n数据已导出到: {csv_path}")
        print(f"共 {store.get_result_count()} 条记录")


if __name__ == '__main__':
    # 运行示例（注意：每个示例都会发送请求，请谨慎运行）
    print("百度指数爬虫使用示例")
    print("注意：请确保已在credentials.yaml中配置Cookie")
    
    # 只运行单次查询示例，避免过多请求
    example_single_query()
    
    # 如需运行其他示例，取消下面的注释
    # example_city_query()
    # example_multiple_years()
    # example_batch_with_export()
    
    print("\n✅ 示例运行完成")
