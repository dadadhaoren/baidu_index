# 百度指数爬虫 - 核心工作流程

## 概述

本项目通过**浏览器自动化**方式爬取百度指数数据，绕过API的反爬限制（10018错误）。核心思路是：控制真实浏览器访问页面，直接从渲染后的HTML中提取数据。

## 技术架构

```
┌─────────────────────────────────────────────────────────────┐
│                    百度指数爬虫系统                           │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │   CLI接口   │  │  脚本入口   │  │  Python API │         │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘         │
│         │                │                │                 │
│         └────────────────┼────────────────┘                 │
│                          ▼                                  │
│  ┌───────────────────────────────────────────────────────┐ │
│  │              BrowserScraper (核心引擎)                 │ │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐     │ │
│  │  │ Cookie管理  │ │ Vue优化    │ │ 反爬检测    │     │ │
│  │  └─────────────┘ └─────────────┘ └─────────────┘     │ │
│  └───────────────────────────────────────────────────────┘ │
│                          │                                  │
│         ┌────────────────┼────────────────┐                │
│         ▼                ▼                ▼                │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │ DrissionPage│  │ 城市编码    │  │ 数据存储    │        │
│  │ (浏览器控制)│  │ 管理器      │  │ (CSV/JSON)  │        │
│  └─────────────┘  └─────────────┘  └─────────────┘        │
└─────────────────────────────────────────────────────────────┘
```

## 核心爬取流程

### 1. 初始化阶段

```python
# 1.1 加载配置和Cookie
scraper = BrowserScraper(headless=True)

# 1.2 启动浏览器（DrissionPage + Chrome）
# 1.3 注入Cookie到浏览器
# 1.4 验证登录状态
scraper.validate_credentials()
```

### 2. 页面访问阶段

```python
# 2.1 构建URL
url = f"https://index.baidu.com/v2/main/index.html#/trend/{keyword}?words={keyword}"

# 2.2 访问页面
page.get(url)

# 2.3 等待页面加载完成
time.sleep(request_delay)
```

### 3. 地区选择阶段（多关键词模式）

百度指数的URL参数`area`在多关键词模式下不生效，必须通过UI/JS选择地区：

```python
# 3.1 优先使用Vue组件方法（快速）
def _select_area_via_js(page, city_name, city_code, province_name):
    # 调用Vue组件的selectProvince和selectCity方法
    js_code = '''
    var region = document.querySelector('.index-region');
    if (region && region.__vue__) {
        vue.selectProvince({label: '广东', value: '913'});
        vue.selectCity({label: '广州', value: '95'});
    }
    '''
    page.run_js(js_code)

# 3.2 失败时回退到UI点击（慢但稳定）
def _select_area_via_ui_click(page, city_name, province_name):
    # 点击地区按钮 → 选择省份 → 选择城市
```

### 4. 日期设置阶段（核心优化点）

这是性能优化的关键，使用Vue直接设置比UI点击快**18-28倍**：

```python
# 4.1 优先使用Vue直接设置（0.5秒/年）
def _set_date_range_via_vue(page, year):
    js_code = f'''
    var picker = document.querySelector('.index-date-range-picker');
    var vue = picker.__vue__;
    vue.start = '{year}-01-01';
    vue.end = '{year}-12-31';
    vue.submit();  # 关键：调用submit()提交更改
    '''
    page.run_js(js_code)

# 4.2 失败时回退到UI点击（10-15秒/年）
def _set_date_range_via_ui(page, year):
    # 点击日期选择器 → 自定义时间 → 选择年份 → 确定

# 4.3 双重失败时抛出异常（反爬检测）
if not vue_success and not ui_success:
    raise ScraperError("可能触发反爬机制")
```

### 5. 数据提取阶段

```python
# 5.1 从页面HTML提取日均值
def _extract_multiple_daily_averages(page, keywords):
    # 方法1: 从veui表格提取（最可靠）
    table = page.ele('css:.veui-table')
    rows = table.eles('css:tbody tr')
    for row in rows:
        keyword = row.eles('css:td')[0].text
        value = row.eles('css:td')[1].text  # 整体日均值
    
    # 方法2: 正则表达式备用
    re.findall(r'整体日均值[^\d]*(\d[\d,]*)', body_text)

# 5.2 反爬检测
if '暂无数据' in body_text and '趋势研究' not in body_text:
    raise ScraperError("检测到反爬机制")
```

### 6. 年份切换优化

同一城市的多个年份，不需要重新加载页面：

```python
# 第一年：完整加载页面
results = scraper.fetch_multiple_keywords_annual_average(
    keywords=["月食"],
    city_code="95",
    year=2011,
    city_name="广州",
    province_name="广东"
)

# 后续年份：只切换日期（快速）
for year in [2012, 2013, 2014, ...]:
    results = scraper._switch_year_and_extract(["月食"], year)
```

## 反爬机制与应对

### 百度指数反爬特点

| 特征 | 表现 |
|------|------|
| 类型 | 静默限流（不报错，返回空数据） |
| 阈值 | ~800请求/小时 |
| 标识 | Cookie绑定 |
| 表现 | 所有值变为12.0（默认值） |

### 检测机制

```python
# 1. 早期检测：日期设置失败
if not _set_date_range_via_vue() and not _set_date_range_via_ui():
    raise ScraperError("可能触发反爬")

# 2. 数据检测：页面显示异常
if '暂无数据' in body_text and '趋势研究' not in body_text:
    raise ScraperError("检测到反爬机制")

# 3. 值检测：连续默认值
if consecutive_zero_count >= 3:
    logger.warning("连续出现默认值，可能触发反爬")
```

### 应对策略

```yaml
# 推荐配置
scraper:
  request_delay: 5        # 请求间隔5秒

anti_crawl:
  batch_size: 30          # 每批30个城市
  batch_rest_minutes: 30  # 批次间休息30分钟
  max_requests_per_hour: 500
```

## 数据流程图

```
┌──────────────┐
│  开始爬取    │
└──────┬───────┘
       ▼
┌──────────────┐
│ 验证Cookie   │──失败──→ 提示更新Cookie
└──────┬───────┘
       ▼ 成功
┌──────────────┐
│ 遍历城市列表 │
└──────┬───────┘
       ▼
┌──────────────────────────────────────┐
│ 对每个城市:                           │
│  1. 加载页面 + 选择地区               │
│  2. 设置第一年日期 (Vue优化)          │
│  3. 提取数据                          │
│  4. 切换年份 (不重新加载页面)         │
│  5. 重复3-4直到所有年份完成           │
└──────┬───────────────────────────────┘
       │
       ▼ 每N个城市
┌──────────────┐
│ 增量保存CSV  │
└──────┬───────┘
       │
       ▼ 检测到反爬?
┌──────────────┐
│ 保存数据     │
│ 停止爬取     │
│ 提示用户     │
└──────────────┘
```

## 关键代码位置

| 功能 | 文件 | 方法 |
|------|------|------|
| 浏览器初始化 | `src/browser_scraper.py` | `_init_browser()` |
| Cookie加载 | `src/browser_scraper.py` | `_load_cookies()` |
| Vue日期设置 | `src/browser_scraper.py` | `_set_date_range_via_vue()` |
| 地区选择 | `src/browser_scraper.py` | `_select_area_via_js()` |
| 数据提取 | `src/browser_scraper.py` | `_extract_multiple_daily_averages()` |
| 反爬检测 | `src/browser_scraper.py` | `_set_date_range()` |
| 城市编码 | `src/city_code_manager.py` | `CityCodeManager` |
| 数据存储 | `src/data_store.py` | `DataStore` |

## 性能指标

| 指标 | 优化前 | 优化后 |
|------|--------|--------|
| 日期设置速度 | 10-15秒/年 | 0.5秒/年 |
| 单城市12年 | ~3分钟 | ~10秒 |
| 362城市×12年 | ~18小时 | ~1小时 |

## 使用示例

### 基础用法

```python
from src.browser_scraper import BrowserScraper

with BrowserScraper(headless=True) as scraper:
    # 验证Cookie
    if not scraper.validate_credentials():
        print("Cookie无效，请更新")
        return
    
    # 爬取单个城市
    result = scraper.fetch_by_city_name("人工智能", "北京", 2023)
    print(f"日均值: {result['daily_average']}")
```

### 批量爬取

```python
# 爬取多个关键词、城市、年份
results = scraper.fetch_batch(
    keywords=["人工智能", "机器人"],
    cities=["北京", "上海", "广州"],
    years=[2020, 2021, 2022, 2023]
)
```

### 生产环境爬取

参考 `scripts/production_crawl_all_cities.py`：

```python
# 1. 第一年使用完整方法（选择地区+设置日期）
results = scraper.fetch_multiple_keywords_annual_average(
    keywords=[keyword],
    city_code=city_code,
    year=years[0],
    city_name=city_name,
    province_name=province
)

# 2. 后续年份只切换日期（快速）
for year in years[1:]:
    results = scraper._switch_year_and_extract([keyword], year)

# 3. 定期保存
if cities_completed % 10 == 0:
    data_store.export_to_csv(f"{output_file}_progress.csv")
```

## 故障恢复

当反爬触发时：

1. **立即停止**：脚本自动保存已完成数据
2. **等待冷却**：建议30分钟以上
3. **更新Cookie**：重新登录获取新Cookie
4. **清理数据**：`python scripts/clean_anti_crawler_data.py <file>`
5. **继续爬取**：`python scripts/resume_lunar_eclipse.py`

## 文件说明

```
scripts/
├── production_crawl_all_cities.py   # 生产环境：爬取所有城市
├── production_crawl_by_city_list.py # 生产环境：按城市列表爬取
├── crawl_lunar_eclipse.py           # 示例：爬取"月食"关键词
├── resume_lunar_eclipse.py          # 断点续传脚本
├── clean_anti_crawler_data.py       # 清理反爬损坏数据
├── merge_csv_files.py               # 合并多个CSV文件
└── pivot_data.py                    # 数据透视（长格式→宽格式）
```
