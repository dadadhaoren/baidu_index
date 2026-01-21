# 月食数据爬取恢复指南

## 当前状态

✅ **反爬检测成功**: 脚本已成功检测到反爬机制并停止  
✅ **数据已保存**: 66个城市的有效数据已保存  
⚠️ **需要清理**: 28个城市的损坏数据（全是12.0）需要移除  
⏳ **待完成**: 还有296个城市（362 - 66 = 296）需要爬取

## 恢复步骤

### 步骤1: 分析数据损坏情况

运行分析脚本查看详细统计：

```bash
python scripts/analyze_corruption.py
```

**预期输出**:
```
总城市数: 94
有效城市: 66
损坏城市 (全是12.0): 28
第一个损坏城市: 银川
最后一个有效城市: 石嘴山
有效数据点: 792
损坏数据点: 336
```

### 步骤2: 清理损坏数据

运行清理脚本移除所有值为12.0的损坏记录：

```bash
python scripts/clean_anti_crawler_data.py output/lunar_eclipse_20260119_104759_interrupted.csv
```

**脚本会**:
1. 自动识别所有值都是12.0的城市
2. 询问是否确认清理
3. 生成清理后的CSV文件（只包含66个有效城市）

**输出文件**: `output/lunar_eclipse_20260119_104759_interrupted_cleaned_YYYYMMDD_HHMMSS.csv`

### 步骤3: 等待反爬冷却

⏰ **建议等待时间**: 至少30分钟，推荐1小时或更长

在等待期间，可以：
- 检查日志文件了解详情
- 准备更新Cookie
- 查看已爬取的数据

### 步骤4: 更新Cookie

**重要**: 必须更新Cookie才能继续爬取！

#### 4.1 获取新Cookie

1. 打开浏览器（Chrome/Edge）
2. 访问 https://index.baidu.com
3. 登录百度账号（如果未登录）
4. 按 `F12` 打开开发者工具
5. 切换到 `Network` (网络) 标签
6. 刷新页面 (`F5`)
7. 点击任意请求（如 `index.html`）
8. 在右侧找到 `Request Headers` (请求头)
9. 找到 `Cookie:` 字段
10. 复制完整的Cookie字符串（很长的一串）

#### 4.2 更新credentials.yaml

打开 `credentials.yaml` 文件，更新 `full_cookie` 字段：

```yaml
auth:
  full_cookie: "在此处粘贴刚才复制的完整Cookie字符串"
```

**注意**: 
- Cookie字符串很长，确保完整复制
- 不要添加额外的空格或换行
- 保存文件后关闭

### 步骤5: 运行恢复脚本

运行恢复脚本从第67个城市继续爬取：

```bash
python scripts/resume_lunar_eclipse.py
```

**脚本会**:
1. 跳过前66个已完成的城市
2. 从第67个城市（银川之后）开始爬取
3. 爬取剩余的296个城市
4. 每10个城市自动保存一次
5. 如果再次触发反爬，自动停止并保存

**预计耗时**: 约4-5小时（296城市 × 12年 × 0.6秒）

### 步骤6: 合并数据

爬取完成后，合并清理后的数据和新数据：

```bash
python scripts/merge_csv_files.py
```

或手动合并：

```python
import pandas as pd

# 读取清理后的数据（66个城市）
df1 = pd.read_csv('output/lunar_eclipse_20260119_104759_interrupted_cleaned_YYYYMMDD_HHMMSS.csv')

# 读取恢复爬取的数据（296个城市）
df2 = pd.read_csv('output/lunar_eclipse_resume_YYYYMMDD_HHMMSS.csv')

# 合并
df_merged = pd.concat([df1, df2], ignore_index=True)

# 保存
df_merged.to_csv('output/lunar_eclipse_complete.csv', index=False, encoding='utf-8-sig')

print(f"合并完成！总城市数: {len(df_merged['city'].unique())}")
print(f"总数据点: {len(df_merged)}")
```

## 故障排除

### 问题1: 恢复脚本再次触发反爬

**原因**: Cookie仍然被标记，或等待时间不够

**解决方案**:
1. 等待更长时间（2-3小时）
2. 使用不同的百度账号获取新Cookie
3. 更换网络环境（如使用VPN或更换IP）

### 问题2: Cookie验证失败

**原因**: Cookie格式错误或已过期

**解决方案**:
1. 重新获取Cookie，确保完整复制
2. 检查Cookie中是否包含 `BDUSS` 字段
3. 确保没有多余的空格或换行符

### 问题3: 数据合并后城市数不对

**原因**: 可能有重复或遗漏

**解决方案**:
```python
import pandas as pd

df = pd.read_csv('output/lunar_eclipse_complete.csv')
cities = df['city'].unique()
print(f"总城市数: {len(cities)}")
print(f"预期: 362")

# 检查每个城市的数据点数
city_counts = df.groupby('city').size()
print("\n数据点不是12的城市:")
print(city_counts[city_counts != 12])
```

## 进度追踪

### 当前进度

- ✅ 已完成: 66/362 城市 (18.2%)
- ⏳ 进行中: 0/362 城市 (0%)
- ⏸️ 待完成: 296/362 城市 (81.8%)

### 数据点统计

- ✅ 已完成: 792/4,344 数据点 (18.2%)
- ❌ 已清理: 336 损坏数据点
- ⏸️ 待完成: 3,552/4,344 数据点 (81.8%)

## 预防措施

为避免再次触发反爬：

1. **增加延迟**: 如果再次触发，可以在 `config.yaml` 中增加 `request_delay`
2. **分批爬取**: 将剩余296个城市分成多批，每批50-100个
3. **Cookie轮换**: 准备多个百度账号，轮换使用
4. **监控日志**: 实时查看日志，发现异常及时停止

## 相关文件

- **事件报告**: `ANTI_CRAWLER_INCIDENT_REPORT.md`
- **原始数据**: `output/lunar_eclipse_20260119_104759_interrupted.csv`
- **清理脚本**: `scripts/clean_anti_crawler_data.py`
- **恢复脚本**: `scripts/resume_lunar_eclipse.py`
- **分析脚本**: `scripts/analyze_corruption.py`
- **日志文件**: `logs/crawl_lunar_eclipse.log`

## 联系支持

如果遇到无法解决的问题，请提供：
1. 日志文件 (`logs/crawl_lunar_eclipse.log`)
2. 错误截图
3. 当前进度统计
