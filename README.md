# 百度指数爬虫系统

百度指数爬虫系统是一个基于Python的数据采集工具，用于从百度指数平台获取特定关键词在不同城市的历年年度日均值数据。

## 核心技术方案

系统采用**浏览器自动化+页面解析**的方式获取数据：
- 使用DrissionPage控制Chrome浏览器访问百度指数页面
- 设置年度时间范围（某年1月1日至12月31日）
- 从渲染后的HTML页面中提取"整体日均值"
- 这种方式可以绑过百度指数API的反爬限制（10018错误）

## 项目结构

```
baidu-index-scraper/
├── src/                        # 源代码目录
│   ├── __init__.py
│   ├── __main__.py             # 模块入口
│   ├── browser_scraper.py      # 浏览器爬虫引擎（核心）
│   ├── city_code_manager.py    # 城市编码管理
│   ├── config_manager.py       # 配置管理
│   ├── task_manager.py         # 任务管理
│   ├── data_store.py           # 数据存储
│   ├── data_quality.py         # 数据质量检查
│   ├── error_handler.py        # 错误处理
│   ├── logger.py               # 日志系统
│   └── cli.py                  # 命令行接口
├── tests/                      # 测试目录
├── data/                       # 数据文件
│   └── city_codes.json         # 城市编码映射（362个城市）
├── examples/                   # 使用示例
│   └── browser_scraper_example.py
├── output/                     # 输出目录
├── logs/                       # 日志目录
├── config.yaml                 # 配置文件
├── credentials.yaml            # 凭证文件（Cookie）
├── requirements.txt            # 依赖列表
└── README.md                   # 项目说明
```

## 安装

1. 克隆项目

2. 创建虚拟环境（可选）：
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # Linux/Mac
   source venv/bin/activate
   ```

3. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```

4. 配置凭证：
   ```bash
   # 复制示例配置文件
   cp credentials.example.yaml credentials.yaml
   # 编辑credentials.yaml，填入您的Cookie
   ```

## 获取Cookie

1. 登录百度指数（https://index.baidu.com）
2. 按F12打开开发者工具
3. 切换到 Network（网络）标签
4. 刷新页面，点击任意一个请求
5. 在右侧找到 Request Headers（请求头）
6. 找到 Cookie 字段，复制整个值
7. 粘贴到 `credentials.yaml` 的 `full_cookie` 字段

## 使用方法

### 命令行使用

```bash
# 单次查询
python -m src.cli -k 旅游 -c 全国 -y 2024

# 批量查询多个城市和年份
python -m src.cli -k 旅游,美食 -c 北京,上海,广州 -y 2023,2024

# 爬取所有城市（362个）的数据
python -m src.cli -k 旅游 -y 2023,2024 --all-cities

# 爬取指定省份的所有城市
python -m src.cli -k 旅游 -y 2023,2024 --all-cities --provinces 广东,浙江

# 设置保存间隔（每5个城市保存一次）
python -m src.cli -k 旅游 -y 2024 --all-cities --save-interval 5

# 导出为Excel
python -m src.cli -k 旅游 -c 全国 -y 2024 -o output/result.xlsx -f excel

# 显示浏览器窗口（调试模式）
python -m src.cli -k 旅游 -c 全国 -y 2024 --no-headless

# 验证Cookie是否有效
python -m src.cli --validate

# 查询城市
python -m src.cli --list-provinces          # 列出所有省份
python -m src.cli --list-cities 广东        # 列出广东省的城市
python -m src.cli --search-city 广州        # 搜索城市
```

### Python代码使用

```python
from src.browser_scraper import BrowserScraper

# 使用上下文管理器自动管理浏览器
with BrowserScraper() as scraper:
    # 单次查询
    result = scraper.fetch_by_city_name("旅游", "广州", 2024)
    print(f"日均值: {result['daily_average']}")
    
    # 多关键词并列爬取（更高效，一次请求获取多个关键词数据）
    # 百度指数支持最多5个关键词同时对比
    results = scraper.fetch_multiple_keywords_annual_average(
        keywords=["旅游", "美食", "购物"],
        city_code="0",  # 全国
        year=2024
    )
    for kw, value in results.items():
        print(f"{kw}: {value}")
    
    # 批量查询（自动使用多关键词并列爬取优化）
    results = scraper.fetch_batch(
        keywords=["旅游", "美食"],
        cities=["北京", "上海"],
        years=[2023, 2024]
    )
```

### 多关键词并列爬取

百度指数支持关键词对比功能，系统利用这一特性实现了多关键词并列爬取：

- 一次页面请求可同时获取最多5个关键词的日均值
- `fetch_batch`方法默认启用此优化，大幅减少请求次数
- 例如：10个关键词 × 5个城市 × 3年 = 150个数据点
  - 传统方式：150次请求
  - 多关键词并列：30次请求（效率提升5倍）

### 爬取所有城市

系统支持一次性爬取所有362个城市的数据，并提供间断保存功能：

```python
from src.browser_scraper import BrowserScraper

with BrowserScraper() as scraper:
    # 爬取所有城市
    results = scraper.fetch_all_cities(
        keywords=["旅游", "美食"],
        years=[2023, 2024],
        save_interval=10  # 每10个城市保存一次
    )
    
    # 只爬取指定省份
    results = scraper.fetch_all_cities(
        keywords=["旅游"],
        years=[2024],
        provinces=["广东", "浙江"],  # 只爬取这两个省份
        save_interval=5
    )
    
    # 爬取单个省份的便捷方法
    results = scraper.fetch_province_cities(
        keywords=["旅游"],
        province="广东",
        years=[2023, 2024]
    )
```

特性：
- 支持间断保存，防止长时间运行中断导致数据丢失
- 自动导出CSV和JSON格式
- 进度回调函数支持
- 认证失败时自动停止

## 配置说明

### config.yaml

```yaml
scraper:
  request_delay: 3      # 请求间隔（秒），建议3秒以上
  headless: true        # 是否无头模式
  timeout: 30           # 页面加载超时

data:
  output_dir: "./output"
  default_format: "csv"

logging:
  level: "INFO"
  file: "./logs/scraper.log"
```

### credentials.yaml

```yaml
auth:
  full_cookie: "BAIDUID=xxx; BDUSS=xxx; ..."  # 完整Cookie字符串
```

## 运行测试

```bash
# 运行所有测试
pytest tests/ -v

# 运行特定测试
pytest tests/test_city_code_manager.py -v
```

## 注意事项

- 请求间隔建议至少3秒，避免触发反爬机制
- Cookie会过期，如遇认证错误请重新获取
- 不要将credentials.yaml提交到版本控制
- 集成测试需要有效Cookie

## 许可

MIT License
