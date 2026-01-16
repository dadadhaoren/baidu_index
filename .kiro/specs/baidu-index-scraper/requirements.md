# 需求文档

## 简介

本系统旨在从百度指数平台爬取特定关键词在不同城市的历年年均指数数据，用于数据分析和研究。

**核心技术方案**：系统采用**浏览器自动化+页面解析**的方式获取数据。通过DrissionPage控制Chrome浏览器访问百度指数页面，设置年度时间范围（某年第一天到最后一天），然后从渲染后的HTML页面中提取"整体日均值"。这种方式可以绑过百度指数API的反爬限制（10018错误）。

## 术语表

- **Baidu_Index_System**: 百度指数爬虫系统
- **BrowserScraper**: 基于浏览器的爬虫引擎，使用DrissionPage控制Chrome
- **Keyword**: 需要查询的搜索关键词
- **City_Code**: 百度指数系统中的城市编码（如：广州=95，深圳=94，全国=0）
- **Province_Vue_Code**: 百度指数Vue组件中的省份编码（如：北京=911，上海=910，广东=913），用于UI操作选择地区
- **Annual_Average_Index**: 某关键词在特定城市的年度平均指数值
- **Daily_Average**: 百度指数页面显示的"整体日均值"，系统从页面HTML中提取此值
- **Full_Cookie**: 完整的浏览器Cookie字符串，用于维持登录状态
- **Index_Data**: 百度指数年度汇总数据，包含年份、城市、整体日均值
- **Data_Store**: 数据存储模块，负责持久化爬取结果
- **DrissionPage**: Python浏览器自动化库，用于控制Chrome浏览器

## 需求

### 需求 1：用户认证管理

**用户故事：** 作为系统管理员，我希望能够配置百度账号的登录凭证，以便系统能够访问百度指数数据。

#### 验收标准

1. WHEN 用户提供完整Cookie字符串 THEN THE Baidu_Index_System SHALL 将Cookie注入浏览器并验证登录状态
2. WHEN Cookie过期或无效 THEN THE Baidu_Index_System SHALL 返回明确的错误信息提示用户更新Cookie
3. WHEN 系统启动时 THEN THE Baidu_Index_System SHALL 从credentials.yaml文件加载Cookie配置
4. THE Baidu_Index_System SHALL 支持通过配置文件设置完整Cookie字符串（full_cookie字段）

### 需求 2：关键词年度数据爬取（浏览器页面解析）

**用户故事：** 作为数据分析师，我希望能够指定关键词和年份，通过浏览器访问页面并提取年度日均值。

#### 验收标准

1. WHEN 用户指定Keyword和年份 THEN THE BrowserScraper SHALL 构建URL并设置时间范围为该年1月1日至12月31日
2. WHEN 页面加载完成 THEN THE BrowserScraper SHALL 从HTML中提取"整体日均值"数值
3. WHEN 用户指定多个Keyword（最多5个） THEN THE BrowserScraper SHALL 在同一页面比较多个关键词并提取各自的日均值
4. WHEN 查询的Keyword在指定年份无数据 THEN THE BrowserScraper SHALL 返回0.0并记录日志
5. WHEN 请求间隔过短 THEN THE BrowserScraper SHALL 自动等待配置的延迟时间（默认3秒）
6. WHEN 多关键词模式下需要切换城市 THEN THE BrowserScraper SHALL 通过UI操作（而非URL参数）选择目标城市

### 需求 3：城市维度数据获取

**用户故事：** 作为研究人员，我希望能够获取关键词在特定城市的年度日均值，以便进行地域分析。

#### 验收标准

1. WHEN 用户指定城市名称和年份（单关键词模式） THEN THE BrowserScraper SHALL 转换为City_Code并构建带area参数的URL
2. THE Baidu_Index_System SHALL 维护完整的城市编码映射表（省份-城市-编码）
3. WHEN 用户提供城市名称 THEN THE CityCodeManager SHALL 自动转换为对应的City_Code
4. WHEN 某个城市在指定年份无该关键词数据 THEN THE BrowserScraper SHALL 记录空值并继续处理其他城市
5. THE Baidu_Index_System SHALL 支持按省份批量查询所有下属城市的年度数据
6. THE Baidu_Index_System SHALL 维护Vue组件省份编码映射表（Province_Vue_Code），用于多关键词模式下的UI城市选择
7. WHEN 多关键词模式下切换城市 THEN THE BrowserScraper SHALL 优先使用JavaScript调用Vue组件方法，失败时回退到UI点击操作

### 需求 4：多年度数据收集

**用户故事：** 作为数据分析师，我希望系统能够批量获取多个年份的数据，以便进行历史趋势分析。

#### 验收标准

1. WHEN 用户指定年份列表 THEN THE BrowserScraper SHALL 逐年访问页面并收集每年的日均值
2. THE BrowserScraper SHALL 为每个年份单独构建URL（startDate和endDate参数）
3. WHEN 某年数据查询失败 THEN THE BrowserScraper SHALL 记录失败原因并继续查询其他年份
4. THE Baidu_Index_System SHALL 生成包含所有年份数据的时间序列结果
5. THE Baidu_Index_System SHALL 在每次页面访问之间添加延迟以避免触发反爬

### 需求 5：数据存储与导出

**用户故事：** 作为用户，我希望爬取的数据能够持久化保存，并支持多种格式导出。

#### 验收标准

1. WHEN 数据爬取完成 THEN THE Data_Store SHALL 将年度日均值数据保存到本地
2. THE Data_Store SHALL 支持CSV、JSON、Excel格式的数据导出
3. THE Data_Store SHALL 使用结构化格式存储数据（关键词、城市、省份、年份、整体日均值）
4. WHEN 重复爬取相同数据 THEN THE Data_Store SHALL 支持增量更新而非完全覆盖
5. THE Data_Store SHALL 记录每次爬取的元数据（爬取时间、数据范围、状态）

### 需求 6：批量任务管理

**用户故事：** 作为用户，我希望能够配置批量爬取任务，系统自动执行并处理多个关键词和城市的组合。

#### 验收标准

1. WHEN 用户提供关键词列表、城市列表和年份列表 THEN THE TaskManager SHALL 生成所有组合的爬取任务（笛卡尔积）
2. THE TaskManager SHALL 按顺序执行任务队列，并在任务间添加配置的延迟时间
3. WHEN 某个任务失败 THEN THE TaskManager SHALL 记录失败原因并继续执行后续任务
4. THE TaskManager SHALL 提供任务进度查询功能（已完成/失败/待执行数量）
5. WHEN 所有任务完成 THEN THE TaskManager SHALL 生成汇总报告（成功率、耗时、失败任务列表）

### 需求 7：错误处理与日志

**用户故事：** 作为系统维护者，我希望系统能够妥善处理各种异常情况，并提供详细的日志记录。

#### 验收标准

1. WHEN 页面加载失败 THEN THE BrowserScraper SHALL 记录错误并标记任务失败
2. WHEN 检测到未登录状态 THEN THE BrowserScraper SHALL 抛出AuthenticationError并通知用户
3. THE Baidu_Index_System SHALL 记录所有页面访问和数据提取的详细日志
4. THE Baidu_Index_System SHALL 区分不同级别的日志（DEBUG、INFO、WARNING、ERROR）
5. WHEN 发生错误 THEN THE Baidu_Index_System SHALL 保存错误信息到任务记录中

### 需求 8：配置管理

**用户故事：** 作为用户，我希望能够通过配置文件灵活设置系统参数。

#### 验收标准

1. THE Baidu_Index_System SHALL 支持通过config.yaml设置请求延迟、浏览器模式等参数
2. THE Baidu_Index_System SHALL 支持配置默认的年份列表和城市列表
3. WHEN 配置文件不存在 THEN THE Baidu_Index_System SHALL 使用合理的默认值
4. THE Baidu_Index_System SHALL 在启动时验证配置文件的有效性
5. WHEN 配置参数无效 THEN THE Baidu_Index_System SHALL 提供清晰的错误提示

### 需求 9：数据质量保证

**用户故事：** 作为数据分析师，我希望系统能够验证数据质量，确保爬取数据的准确性。

#### 验收标准

1. THE BrowserScraper SHALL 验证提取的日均值数据是否为有效数值（非负数）
2. WHEN 页面中未找到日均值数据 THEN THE BrowserScraper SHALL 检查是否显示"暂无数据"
3. THE Baidu_Index_System SHALL 验证年份范围的合理性（不早于百度指数上线时间）
4. THE Baidu_Index_System SHALL 提供数据质量报告（成功率、异常率、缺失率）
5. WHEN 数据质量低于阈值 THEN THE Baidu_Index_System SHALL 发出警告

### 需求 10：命令行界面

**用户故事：** 作为用户，我希望能够通过命令行方便地使用系统的各项功能。

#### 验收标准

1. THE Baidu_Index_System SHALL 提供命令行接口支持单次查询和批量查询操作
2. THE Baidu_Index_System SHALL 支持通过命令行参数指定关键词（-k）、城市（-c）、年份（-y）
3. THE Baidu_Index_System SHALL 提供帮助文档（--help）和使用示例
4. WHEN 命令行参数错误 THEN THE Baidu_Index_System SHALL 显示清晰的错误信息和正确用法
5. THE Baidu_Index_System SHALL 支持交互式模式（-i）和批处理模式

### 需求 11：浏览器控制

**用户故事：** 作为用户，我希望能够控制浏览器的运行模式，以便在调试时查看浏览器行为。

#### 验收标准

1. THE BrowserScraper SHALL 默认以无头模式（headless）运行浏览器
2. WHEN 用户指定--no-headless参数 THEN THE BrowserScraper SHALL 显示浏览器窗口
3. THE BrowserScraper SHALL 在任务完成或发生错误时正确关闭浏览器
4. THE BrowserScraper SHALL 支持上下文管理器（with语句）自动管理浏览器生命周期
5. THE BrowserScraper SHALL 配置浏览器禁用GPU和沙箱以提高稳定性

### 需求 12：反爬虫检测与数据验证

**用户故事：** 作为数据分析师，我希望系统能够检测反爬虫触发并验证数据真实性，避免将反爬虫导致的零值误认为真实数据。

#### 验收标准

1. WHEN 爬取返回的daily_average为0.0 THEN THE BrowserScraper SHALL 验证该值是否为反爬虫触发导致的假零值
2. THE BrowserScraper SHALL 检测页面是否显示"暂无数据"、"没有找到"等合法零值标识
3. WHEN 检测到反爬虫触发（连续多个城市返回0.0） THEN THE BrowserScraper SHALL 记录警告日志
4. THE BrowserScraper SHALL 提供validate_result()方法区分真实零值和反爬虫零值
5. THE Baidu_Index_System SHALL 在数据导出时标记可疑的零值记录（status字段）

### 需求 13：反爬虫缓解策略

**用户故事：** 作为系统管理员，我希望系统能够实施反爬虫缓解策略，降低被检测和封禁的风险。

#### 验收标准

1. THE BrowserScraper SHALL 支持配置可变的请求延迟（默认3秒，可增加到5-10秒）
2. WHEN 检测到反爬虫触发 THEN THE BrowserScraper SHALL 自动增加请求延迟
3. THE BrowserScraper SHALL 支持每N个城市后刷新浏览器会话（清除缓存、重新加载Cookie）
4. THE BrowserScraper SHALL 提供refresh_session()方法重置浏览器状态
5. THE BrowserScraper SHALL 在每批任务开始前验证Cookie有效性
6. THE Baidu_Index_System SHALL 支持配置反爬虫缓解参数（延迟倍数、会话刷新间隔）

### 需求 14：零值数据修复

**用户故事：** 作为数据分析师，我希望能够识别并重新爬取反爬虫导致的零值数据，确保数据完整性。

#### 验收标准

1. THE Baidu_Index_System SHALL 提供脚本识别CSV文件中的零值记录
2. THE Baidu_Index_System SHALL 区分完全失败的城市（60条全为0）和部分失败的城市
3. THE Baidu_Index_System SHALL 提供重新爬取零值记录的脚本
4. WHEN 重新爬取零值数据 THEN THE BrowserScraper SHALL 使用更长的延迟和会话刷新策略
5. THE Baidu_Index_System SHALL 支持将修复后的数据合并回原始数据集
6. THE Baidu_Index_System SHALL 生成零值修复报告（修复前后对比、成功率）
