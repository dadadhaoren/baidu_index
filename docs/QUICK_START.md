# 快速开始

## 5分钟上手

### 1. 安装

```bash
git clone https://github.com/your-username/baidu-index-scraper.git
cd baidu-index-scraper
pip install -r requirements.txt
```

### 2. 配置Cookie

```bash
cp credentials.example.yaml credentials.yaml
```

获取Cookie：
1. 登录 https://index.baidu.com
2. F12 → Network → 任意请求 → Cookie
3. 复制到 `credentials.yaml` 的 `full_cookie` 字段

### 3. 验证

```bash
python -m src.cli --validate
```

### 4. 开始爬取

```bash
# 单次查询
python -m src.cli -k 人工智能 -c 北京 -y 2023

# 批量查询
python -m src.cli -k 人工智能,机器人 -c 北京,上海 -y 2022,2023

# 爬取所有城市
python -m src.cli -k 人工智能 -y 2023 --all-cities
```

## 生产环境爬取

对于大规模爬取（如362城市×12年），推荐使用生产脚本：

```bash
# 编辑脚本中的关键词和年份
python scripts/production_crawl_all_cities.py
```

特点：
- 自动增量保存
- 反爬检测与自动停止
- 断点续传支持

## 常见问题

### Q: Cookie多久过期？
A: 通常1-7天，建议每次爬取前验证。

### Q: 触发反爬怎么办？
A: 
1. 等待30分钟以上
2. 重新获取Cookie
3. 运行 `scripts/clean_anti_crawler_data.py` 清理损坏数据
4. 继续爬取

### Q: 如何提高爬取速度？
A: 系统已内置Vue优化，日期设置速度提升18-28倍。不建议进一步加速，以免触发反爬。

## 下一步

- 阅读 [核心工作流程](CORE_WORKFLOW.md) 了解技术细节
- 查看 `examples/` 目录获取更多示例
