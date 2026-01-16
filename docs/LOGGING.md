# 日志系统文档

## 概述

百度指数爬虫系统使用Python标准库的`logging`模块实现日志记录功能。日志系统支持：

- 多级别日志（DEBUG, INFO, WARNING, ERROR, CRITICAL）
- 控制台和文件双输出
- 日志文件自动轮转
- 从配置文件加载日志设置
- 动态调整日志级别

## 快速开始

### 基础使用

```python
from src.logger import setup_logging, get_logger

# 配置日志系统
setup_logging(log_level="INFO")

# 获取日志记录器
logger = get_logger(__name__)

# 记录日志
logger.info("这是一条信息日志")
logger.warning("这是一条警告日志")
logger.error("这是一条错误日志")
```

### 从配置文件加载

```python
from src.config_manager import ConfigManager
from src.logger import setup_logging_from_config

# 加载配置
config = ConfigManager("config.yaml")

# 从配置文件设置日志
setup_logging_from_config(config)
```

配置文件示例（`config.yaml`）：

```yaml
logging:
  level: "INFO"
  file: "./logs/scraper.log"
```

## 日志级别

系统支持以下日志级别（从低到高）：

| 级别 | 用途 | 示例 |
|------|------|------|
| DEBUG | 详细的调试信息 | 变量值、函数调用、中间结果 |
| INFO | 一般信息 | 任务开始/完成、配置加载 |
| WARNING | 警告信息 | 可恢复的错误、不推荐的用法 |
| ERROR | 错误信息 | 任务失败、异常情况 |
| CRITICAL | 严重错误 | 系统崩溃、致命错误 |

## 日志格式

默认日志格式：

```
2025-01-15 10:30:45 - INFO - src.scraper - 爬虫引擎初始化完成
```

格式说明：
- `2025-01-15 10:30:45`：时间戳
- `INFO`：日志级别
- `src.scraper`：模块名称
- `爬虫引擎初始化完成`：日志消息

## 日志输出

### 控制台输出

默认情况下，日志会输出到控制台（标准输出）。

### 文件输出

日志文件默认保存在 `./logs/scraper.log`。

#### 日志轮转

当日志文件达到10MB时，系统会自动创建新的日志文件：

- `scraper.log`：当前日志文件
- `scraper.log.1`：第一个备份文件
- `scraper.log.2`：第二个备份文件
- ...
- `scraper.log.5`：第五个备份文件（最多保留5个备份）

## API参考

### setup_logging()

配置日志系统。

```python
def setup_logging(
    log_file: Optional[str] = None,
    log_level: str = "INFO",
    console_output: bool = True,
    file_output: bool = True,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5
) -> None:
```

**参数：**
- `log_file`：日志文件路径，默认为 `./logs/scraper.log`
- `log_level`：日志级别，默认为 `INFO`
- `console_output`：是否输出到控制台，默认为 `True`
- `file_output`：是否输出到文件，默认为 `True`
- `max_bytes`：单个日志文件最大字节数，默认为10MB
- `backup_count`：保留的备份文件数量，默认为5

### setup_logging_from_config()

从配置管理器加载日志配置。

```python
def setup_logging_from_config(config_manager) -> None:
```

**参数：**
- `config_manager`：ConfigManager实例

### get_logger()

获取日志记录器。

```python
def get_logger(name: str) -> logging.Logger:
```

**参数：**
- `name`：日志记录器名称，通常使用 `__name__`

**返回：**
- 日志记录器实例

### set_log_level()

动态设置日志级别。

```python
def set_log_level(level: str) -> None:
```

**参数：**
- `level`：日志级别（DEBUG, INFO, WARNING, ERROR, CRITICAL）

## 使用示例

### 示例1：基础日志记录

```python
from src.logger import setup_logging, get_logger

# 配置日志
setup_logging(log_level="INFO")

# 获取日志记录器
logger = get_logger(__name__)

# 记录不同级别的日志
logger.debug("调试信息")
logger.info("一般信息")
logger.warning("警告信息")
logger.error("错误信息")
logger.critical("严重错误")
```

### 示例2：模块化日志

```python
from src.logger import setup_logging, get_logger

# 配置日志
setup_logging(log_level="INFO")

# 不同模块使用不同的日志记录器
logger_scraper = get_logger("scraper")
logger_parser = get_logger("parser")

logger_scraper.info("开始爬取数据")
logger_parser.info("解析数据中")
```

### 示例3：异常日志记录

```python
from src.logger import get_logger

logger = get_logger(__name__)

try:
    # 可能抛出异常的代码
    result = 1 / 0
except Exception as e:
    logger.error(f"发生错误: {e}", exc_info=True)
```

使用 `exc_info=True` 参数可以记录完整的堆栈跟踪信息。

### 示例4：动态调整日志级别

```python
from src.logger import setup_logging, get_logger, set_log_level

# 初始配置为INFO级别
setup_logging(log_level="INFO")
logger = get_logger(__name__)

logger.debug("这条消息不会显示")
logger.info("这条消息会显示")

# 切换到DEBUG级别
set_log_level("DEBUG")

logger.debug("现在这条消息会显示")
```

## 最佳实践

1. **在模块开头获取日志记录器**
   ```python
   import logging
   from src.logger import get_logger
   
   logger = get_logger(__name__)
   ```

2. **使用合适的日志级别**
   - 使用DEBUG记录详细的调试信息
   - 使用INFO记录重要的业务流程
   - 使用WARNING记录可恢复的问题
   - 使用ERROR记录错误和异常
   - 使用CRITICAL记录严重错误

3. **记录异常时包含堆栈信息**
   ```python
   try:
       # 代码
   except Exception as e:
       logger.error(f"操作失败: {e}", exc_info=True)
   ```

4. **避免在循环中记录过多日志**
   ```python
   # 不好的做法
   for item in items:
       logger.info(f"处理 {item}")  # 可能产生大量日志
   
   # 好的做法
   logger.info(f"开始处理 {len(items)} 个项目")
   for item in items:
       # 处理逻辑
       pass
   logger.info("处理完成")
   ```

5. **使用格式化字符串**
   ```python
   # 推荐
   logger.info(f"用户 {username} 登录成功")
   
   # 也可以
   logger.info("用户 %s 登录成功", username)
   ```

## 配置文件说明

在 `config.yaml` 中配置日志：

```yaml
logging:
  # 日志级别：DEBUG, INFO, WARNING, ERROR, CRITICAL
  level: "INFO"
  
  # 日志文件路径
  file: "./logs/scraper.log"
```

## 故障排查

### 日志文件未创建

**问题：** 日志文件没有生成。

**解决方案：**
1. 检查日志目录是否有写入权限
2. 确保调用了 `setup_logging()` 或 `setup_logging_from_config()`
3. 检查 `file_output` 参数是否为 `True`

### 日志级别不生效

**问题：** 设置了DEBUG级别但看不到DEBUG日志。

**解决方案：**
1. 确保在记录日志之前调用了 `setup_logging()`
2. 检查配置文件中的日志级别设置
3. 使用 `set_log_level()` 动态调整级别

### 日志重复输出

**问题：** 同一条日志输出多次。

**解决方案：**
1. 避免多次调用 `setup_logging()`
2. 使用 `logging.getLogger().handlers.clear()` 清除旧的处理器

## 相关文档

- [Python logging 官方文档](https://docs.python.org/3/library/logging.html)
- [配置管理文档](./CONFIG.md)
- [错误处理文档](./ERROR_HANDLING.md)
