# 集成测试说明

## 概述

集成测试验证百度指数爬虫系统的完整工作流程，包括：
- 完整爬取流程（认证→爬取→解析→返回结果）
- 多城市爬取
- 多年份爬取
- 批量爬取（笛卡尔积）
- 错误处理和隔离

## 运行集成测试

### 前提条件

集成测试需要有效的百度BDUSS凭证才能运行。请确保：

1. 已登录百度账号
2. 获取BDUSS Cookie值
3. 设置环境变量

### 设置BDUSS环境变量

**Windows (PowerShell):**
```powershell
$env:BAIDU_BDUSS="your_bduss_value_here"
```

**Windows (CMD):**
```cmd
set BAIDU_BDUSS=your_bduss_value_here
```

**Linux/Mac:**
```bash
export BAIDU_BDUSS="your_bduss_value_here"
```

### 运行测试

**运行所有集成测试:**
```bash
pytest tests/test_scraper_integration.py -v -s -m integration
```

**运行不需要凭证的测试:**
```bash
pytest tests/test_scraper_integration.py::TestScraperIntegrationWithoutCredentials -v
```

**运行特定测试:**
```bash
# 测试完整爬取流程
pytest tests/test_scraper_integration.py::TestScraperIntegration::test_complete_scraping_workflow -v -s

# 测试多城市爬取
pytest tests/test_scraper_integration.py::TestScraperIntegration::test_multiple_cities_scraping -v -s

# 测试多年份爬取
pytest tests/test_scraper_integration.py::TestScraperIntegration::test_multiple_years_scraping -v -s
```

**跳过集成测试（运行其他测试）:**
```bash
pytest -m "not integration"
```

## 测试说明

### TestScraperIntegration

需要有效BDUSS凭证的集成测试：

1. **test_complete_scraping_workflow**: 测试完整爬取流程
   - 验证认证
   - 测试连接
   - 执行单次爬取
   - 验证结果有效性

2. **test_multiple_cities_scraping**: 测试多城市爬取
   - 批量爬取多个城市
   - 验证每个城市的结果
   - 确保数据完整性

3. **test_multiple_years_scraping**: 测试多年份爬取
   - 批量爬取多个年份
   - 验证每个年份的结果
   - 确保时间序列完整

4. **test_batch_scraping**: 测试批量爬取
   - 测试关键词×城市×年份的笛卡尔积
   - 验证任务数量正确
   - 确保所有组合都被处理

5. **test_error_handling_invalid_city**: 测试错误处理
   - 验证无效城市名称的处理
   - 确保抛出正确的异常

6. **test_error_isolation_in_batch**: 测试错误隔离
   - 验证单个任务失败不影响其他任务
   - 确保批量处理的健壮性

### TestScraperIntegrationWithoutCredentials

不需要凭证的集成测试：

1. **test_city_query_functions**: 测试城市查询功能
   - 测试获取城市信息
   - 测试搜索城市
   - 测试获取省份列表
   - 测试按省份查询城市

## 注意事项

1. **速率限制**: 集成测试使用较低的请求速率（5次/分钟）以避免触发反爬机制
2. **测试数据**: 使用最小数据集进行测试，避免过多请求
3. **凭证安全**: 不要将BDUSS凭证提交到版本控制系统
4. **测试时间**: 集成测试可能需要较长时间，因为涉及真实的网络请求
5. **网络依赖**: 测试需要稳定的网络连接

## 故障排除

### 测试被跳过

如果看到 "需要BAIDU_BDUSS环境变量"，说明：
- 未设置BAIDU_BDUSS环境变量
- 环境变量值为空

解决方法：按照上述说明设置环境变量

### 认证失败

如果看到 "认证失败，请检查BDUSS凭证"，说明：
- BDUSS凭证无效或已过期
- BDUSS凭证格式不正确

解决方法：
1. 重新登录百度账号
2. 获取新的BDUSS值
3. 更新环境变量

### 连接超时

如果测试超时，可能是：
- 网络连接不稳定
- 百度服务器响应慢
- 触发了反爬限制

解决方法：
1. 检查网络连接
2. 稍后重试
3. 降低请求频率

## 持续集成

在CI/CD环境中运行集成测试：

```yaml
# GitHub Actions 示例
- name: Run integration tests
  env:
    BAIDU_BDUSS: ${{ secrets.BAIDU_BDUSS }}
  run: |
    pytest tests/test_scraper_integration.py -v -s -m integration
```

注意：需要在CI/CD平台的密钥管理中配置BAIDU_BDUSS。
