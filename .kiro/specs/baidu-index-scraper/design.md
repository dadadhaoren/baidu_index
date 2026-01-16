# 设计文档

## 概述

百度指数爬虫系统是一个基于Python的数据采集工具，用于从百度指数平台（index.baidu.com）获取特定关键词在不同城市的历年年度日均值数据。

**核心技术方案**：系统采用**浏览器自动化+页面解析**的方式获取数据，使用DrissionPage库控制Chrome浏览器访问百度指数页面，从渲染后的HTML中提取"整体日均值"。这种方式可以绑过百度指数API的反爬限制（10018错误）。

## 架构

系统采用模块化设计，以BrowserScraper为核心：

```mermaid
graph TB
    CLI[命令行接口] --> TaskManager[任务管理器]
    TaskManager --> BrowserScraper[浏览器爬虫引擎]
    TaskManager --> DataStore[数据存储]
    
    BrowserScraper --> CityCodeManager[城市编码管理]
    BrowserScraper --> ConfigManager[配置管理]
    BrowserScraper --> DrissionPage[DrissionPage浏览器控制]
    
    DrissionPage --> Chrome[Chrome浏览器]
    Chrome --> BaiduIndex[百度指数页面]
    
    DataStore --> CSVExporter[CSV导出]
    DataStore --> JSONExporter[JSON导出]
    DataStore --> ExcelExporter[Excel导出]
    
    Logger[日志系统] -.-> BrowserScraper
    Logger -.-> TaskManager
    
    ErrorHandler[错误处理] -.-> BrowserScraper
```

### 架构说明

- **命令行接口（CLI）**：用户交互入口，解析命令行参数
- **任务管理器（TaskManager）**：协调批量爬取任务的执行流程
- **浏览器爬虫引擎（BrowserScraper）**：核心模块，控制浏览器访问页面并提取数据
- **城市编码管理（CityCodeManager）**：维护城市名称与编码的映射
- **数据存储（DataStore）**：数据持久化和导出
- **配置管理（ConfigManager）**：统一管理系统配置
- **日志系统（Logger）**：记录运行日志和错误信息
- **错误处理（ErrorHandler）**：统一的错误分类和处理

## 组件和接口

### 1. 浏览器爬虫引擎（BrowserScraper）- 核心模块

**职责**：控制Chrome浏览器访问百度指数页面，从HTML中提取日均值数据

**接口**：
```python
class BrowserScraper:
    def __init__(
        self,
        config_path: str = "config.yaml",
        credentials_path: str = "credentials.yaml",
        headless: bool = True,
        city_code_manager: Optional[CityCodeManager] = None
    ):
        """初始化浏览器爬虫引擎"""
        
    def fetch_annual_average(self, keyword: str, city_code: str, year: int) -> float:
        """获取指定关键词在指定城市和年份的年度日均值
        
        Args:
            keyword: 关键词
            city_code: 城市编码（"0"表示全国）
            year: 年份
            
        Returns:
            年度日均值
        """
        
    def fetch_by_city_name(self, keyword: str, city_name: str, year: int) -> Dict[str, Any]:
        """根据城市名称获取年度日均值"""
        
    def fetch_batch(self, keywords: List[str], cities: List[str], 
                   years: List[int]) -> List[Dict[str, Any]]:
        """批量爬取（关键词×城市×年份的笛卡尔积）"""
        
    def validate_credentials(self) -> bool:
        """验证Cookie是否有效"""
        
    def close(self) -> None:
        """关闭浏览器"""
```

**实现要点**：
- 使用DrissionPage的ChromiumPage控制浏览器
- Cookie从credentials.yaml的full_cookie字段加载
- URL格式：`https://index.baidu.com/v2/main/index.html#/trend/{keyword}?words={keyword}&area={city_code}&startDate={date}&endDate={date}`
- 使用正则表达式从页面文本中提取"整体日均值"
- 支持上下文管理器（with语句）

**多关键词模式**：
- 最多支持5个关键词同时比较
- URL参数（area、startDate、endDate）在多关键词模式下不生效
- 必须通过UI操作选择城市和日期范围
- 城市选择优先使用JavaScript调用Vue组件方法（selectProvince/selectCity）
- 失败时回退到UI点击操作

**Vue组件省份编码映射**：
```python
PROVINCE_CODE_MAP = {
    '北京': '911', '上海': '910', '天津': '912', '重庆': '904',
    '广东': '913', '浙江': '917', '江苏': '916', ...
}
```

### 2. 城市编码管理（CityCodeManager）

**职责**：维护城市名称与百度指数城市编码的映射关系

**接口**：
```python
class CityCodeManager:
    def __init__(self, data_file: str = "data/city_codes.json"):
        """初始化城市编码管理器"""
        
    def get_city_code(self, city_name: str) -> str:
        """根据城市名称获取城市编码"""
        
    def get_city_by_code(self, code: str) -> Optional[Dict[str, str]]:
        """根据编码获取城市信息"""
        
    def get_cities_by_province(self, province_name: str) -> List[Dict[str, str]]:
        """获取指定省份的所有城市"""
        
    def search_city(self, keyword: str) -> List[Dict[str, str]]:
        """模糊搜索城市"""
        
    def get_all_provinces(self) -> List[str]:
        """获取所有省份列表"""
```

**数据结构**：
```json
{
    "province": "广东",
    "city": "广州",
    "code": "95"
}
```

### 3. 任务管理器（TaskManager）

**职责**：管理批量爬取任务的执行，支持BrowserScraper

**接口**：
```python
class TaskManager:
    def __init__(self, scraper: BrowserScraper = None, 
                 data_store: DataStore = None,
                 request_delay: float = 3.0):
        """初始化任务管理器"""
        
    def create_tasks(self, keywords: List[str], cities: List[Dict[str, str]],
                    years: List[int]) -> List[Task]:
        """创建任务列表（笛卡尔积）"""
        
    def execute_tasks(self, tasks: List[Task] = None, 
                     delay: float = None) -> TaskReport:
        """执行任务列表"""
        
    def stop(self) -> None:
        """请求停止任务执行"""
        
    def get_progress(self) -> Dict[str, Any]:
        """获取任务执行进度"""
        
    def generate_report(self) -> TaskReport:
        """生成任务执行报告"""
```

**任务数据结构**：
```python
@dataclass
class Task:
    keyword: str
    city: str
    city_code: str
    year: int
    province: str = ""
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[float] = None
    error: Optional[str] = None
```

### 4. 数据存储模块（DataStore）

**职责**：数据持久化和导出

**接口**：
```python
class DataStore:
    def __init__(self, output_dir: str = "./output"):
        """初始化数据存储"""
        
    def save_result(self, keyword: str, city: str, year: int,
                   daily_average: float, metadata: dict = None) -> None:
        """保存单条结果"""
        
    def export_csv(self, filename: str) -> str:
        """导出为CSV文件"""
        
    def export_json(self, filename: str) -> str:
        """导出为JSON文件"""
        
    def export_excel(self, filename: str) -> str:
        """导出为Excel文件"""
        
    def get_all_results(self) -> List[Dict]:
        """获取所有结果"""
```

### 5. 配置管理（ConfigManager）

**职责**：统一管理系统配置

**配置文件结构（config.yaml）**：
```yaml
scraper:
  request_delay: 3      # 请求间隔（秒）
  headless: true        # 是否无头模式
  timeout: 30           # 页面加载超时
  
data:
  output_dir: "./output"
  default_format: "csv"
  
logging:
  level: "INFO"
  file: "./logs/scraper.log"
```

**凭证文件结构（credentials.yaml）**：
```yaml
auth:
  full_cookie: "BAIDUID=xxx; BDUSS=xxx; ..."  # 完整Cookie字符串
```

### 6. 命令行接口（CLI）

**职责**：提供用户交互界面

**命令行参数**：
```bash
# 单次查询
python -m src.cli -k 旅游 -c 全国 -y 2024

# 批量查询
python -m src.cli -k 旅游,美食 -c 北京,上海 -y 2023,2024

# 导出结果
python -m src.cli -k 旅游 -c 全国 -y 2024 -o output/result.xlsx -f excel

# 交互式模式
python -m src.cli --interactive

# 显示浏览器（调试）
python -m src.cli -k 旅游 -c 全国 -y 2024 --no-headless

# 城市查询
python -m src.cli --list-provinces
python -m src.cli --list-cities 广东
python -m src.cli --search-city 广州

# 验证凭证
python -m src.cli --validate
```

## 数据模型

### 爬取结果数据

```python
{
    "keyword": "旅游",
    "city": "广州",
    "province": "广东",
    "city_code": "95",
    "year": 2024,
    "daily_average": 12345.0,
    "crawl_time": "2025-01-15 10:30:00",
    "status": "success"
}
```

### 任务报告数据

```python
@dataclass
class TaskReport:
    total_tasks: int
    completed: int
    failed: int
    success_rate: float
    start_time: datetime
    end_time: datetime
    duration: timedelta
    failed_tasks: List[Task]
```

## 正确性属性

*属性是一个特征或行为，应该在系统的所有有效执行中保持为真。*

### 属性 1：年度时间范围正确性

*对于任意*年份输入，系统生成的URL应包含startDate为该年1月1日，endDate为该年12月31日。

**验证：需求 2.1**

### 属性 2：城市名称到编码的双射性

*对于任意*有效的城市名称，转换为城市编码后再查询城市名称，应返回原始城市名称。

**验证：需求 3.3**

### 属性 3：批量任务完整性

*对于任意*关键词列表K、城市列表C和年份列表Y，生成的任务数量应等于 |K| × |C| × |Y|。

**验证：需求 6.1**

### 属性 4：任务失败隔离性

*对于任意*任务列表，如果某个任务失败，后续任务仍应被执行，且失败任务数加成功任务数应等于总任务数。

**验证：需求 6.3**

### 属性 5：数据有效性验证

*对于任意*爬取返回的日均值数据，该值应为非负数值（>= 0）。

**验证：需求 9.1**

### 属性 6：配置文件序列化往返一致性

*对于任意*有效的配置对象，保存到文件后再加载，应得到等价的配置对象。

**验证：需求 8.1, 8.3**

### 属性 7：数据导出格式一致性

*对于任意*爬取结果数据集，导出为CSV/JSON/Excel后再导入，应包含相同的数据记录。

**验证：需求 5.2, 5.3**

### 属性 8：增量更新幂等性

*对于任意*已存在的数据记录，重复保存相同的（关键词、城市、年份）组合，应更新该记录而不是创建重复记录。

**验证：需求 5.4**

### 属性 9：反爬虫零值检测准确性

*对于任意*爬取返回的0.0值，如果页面包含"暂无数据"或"没有找到"等标识，应标记为真实零值；否则应标记为可疑零值（潜在反爬虫）。

**验证：需求 12.1, 12.2, 12.4**

### 属性 10：会话刷新后功能恢复

*对于任意*浏览器会话，调用refresh_session()后，应能继续正常爬取数据，且登录状态保持有效。

**验证：需求 13.3, 13.4**

## 错误处理

### 错误类型

1. **认证错误（AuthenticationError）**
   - Cookie无效或过期、页面显示"请登录"
   - 处理：暂停任务，通知用户更新Cookie
   - 不可重试

2. **爬取错误（ScraperError）**
   - 无法从页面提取日均值
   - 处理：记录错误，标记任务失败
   - 不可重试

3. **城市编码错误（CityCodeError）**
   - 城市名称不存在
   - 处理：跳过该城市，继续其他任务
   - 不可重试

4. **配置错误（ConfigError）**
   - 配置文件格式错误、参数无效
   - 处理：使用默认值或终止程序
   - 不可重试

5. **网络错误（NetworkError）**
   - 页面加载超时
   - 处理：记录错误，标记任务失败
   - 可考虑重试

6. **反爬虫错误（AntiCrawlError）**
   - 连续多个城市返回0.0值
   - 页面未显示"暂无数据"等合法标识
   - 处理：增加延迟、刷新会话、暂停任务
   - 可重试（使用更长延迟）

## 反爬虫缓解策略

### 检测机制

1. **零值模式检测**
   - 跟踪连续零值记录数量
   - 当连续N个城市（N=5）返回0.0时触发警告
   - 区分真实零值（页面显示"暂无数据"）和反爬虫零值

2. **页面内容验证**
   - 检查页面是否包含"暂无数据"、"没有找到"等标识
   - 验证日均值表格是否正常加载
   - 检测是否出现验证码或登录提示

### 缓解措施

1. **自适应延迟**
   - 默认延迟：3秒
   - 检测到反爬虫后：5-10秒
   - 配置参数：`anti_crawl.adaptive_delay`, `anti_crawl.delay_multiplier`

2. **会话刷新**
   - 每N个城市（N=50）刷新浏览器会话
   - 清除浏览器缓存
   - 重新加载Cookie
   - 重置浏览器状态
   - 配置参数：`anti_crawl.session_refresh_interval`

3. **凭证验证**
   - 每批任务开始前验证Cookie有效性
   - 失败时暂停任务并通知用户

4. **重试机制**
   - 零值记录最多重试3次
   - 每次重试使用更长延迟
   - 重试前刷新会话

### 零值数据修复流程

1. **分析阶段**（scripts/analyze_zero_values.py）
   - 读取interrupted CSV文件
   - 识别所有daily_average=0.0的记录
   - 统计完全失败的城市（60条全为0）
   - 统计部分失败的城市（部分为0）
   - 生成零值分析报告

2. **修复阶段**（scripts/production_crawl_fix_zeros.py）
   - 按城市分组零值记录
   - 使用反爬虫缓解策略重新爬取：
     * 请求延迟：5-10秒
     * 每10个城市刷新会话
     * 最多重试3次
   - 实时保存修复结果

3. **合并阶段**（DataStore.merge_results()）
   - 用新数据覆盖旧数据中的零值记录
   - 保留非零值的原始数据
   - 生成合并报告

### 配置示例

```yaml
scraper:
  request_delay: 3
  headless: true
  timeout: 30
  
anti_crawl:
  adaptive_delay: true           # 启用自适应延迟
  delay_multiplier: 2.0          # 检测到反爬虫时延迟倍数
  session_refresh_interval: 50   # 每50个城市刷新会话
  consecutive_zero_threshold: 5  # 连续5个零值触发警告
  max_retries: 3                 # 最大重试次数
```

## 测试策略

### 单元测试

1. **CityCodeManager测试**
   - 测试城市名称到编码转换
   - 测试省份查询
   - 测试模糊搜索

2. **ConfigManager测试**
   - 测试配置加载和保存
   - 测试默认值处理

3. **DataStore测试**
   - 测试数据保存和加载
   - 测试各种格式导出
   - 测试增量更新

4. **TaskManager测试**
   - 测试任务创建（笛卡尔积）
   - 测试任务执行和进度跟踪
   - 测试报告生成

### 属性测试

使用Hypothesis框架验证正确性属性：

1. **属性 2测试**：城市名称到编码的双射性
2. **属性 3测试**：批量任务完整性
3. **属性 4测试**：任务失败隔离性
4. **属性 7测试**：数据导出格式一致性
5. **属性 8测试**：增量更新幂等性

### 集成测试

1. **BrowserScraper集成测试**（需要有效Cookie）
   - 测试单次查询
   - 测试批量查询
   - 测试错误处理

2. **端到端测试**
   - 测试CLI命令
   - 测试完整流程：爬取→存储→导出
