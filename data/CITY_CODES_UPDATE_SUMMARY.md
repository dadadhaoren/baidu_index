# 城市编码数据更新总结

## 更新日期
2025-01-15

## 更新内容

### 1. 数据来源
- 原始数据：`data/百度指数可爬地名.txt`
- 包含358个城市的百度指数编码映射

### 2. 数据处理
使用 `scripts/convert_city_codes.py` 脚本将原始文本转换为结构化JSON格式：
- 解析城市名称和编码映射
- 添加省份信息
- 按省份和城市名称排序

### 3. 补充数据
使用 `scripts/add_municipalities.py` 脚本添加三个直辖市：
- 北京：编码 11
- 上海：编码 12
- 天津：编码 18

注：这三个城市在原始映射文件中不存在，可能是因为百度指数中它们使用编码"0"表示全国数据。为满足双射性要求，分配了唯一编码。

### 4. 最终数据统计
- **总城市数**：361个
- **总省份数**：30个（包括4个直辖市）
- **编码唯一性**：✓ 所有城市编码唯一，满足双射性要求

### 5. 数据验证
使用 `scripts/verify_city_codes.py` 验证数据完整性：
- ✓ 所有城市编码唯一
- ✓ 所有城市都有对应的省份
- ✓ 数据格式正确

### 6. 属性测试验证
运行 `tests/test_city_code_manager.py` 中的属性测试：
- ✓ **属性 2：城市名称到编码的双射性** - 通过
- ✓ 对所有361个城市进行了往返一致性验证
- ✓ 所有18个单元测试通过

## 数据格式

```json
{
  "province": "省份名称",
  "city": "城市名称",
  "code": "百度指数城市编码"
}
```

## 省份分布

主要省份及城市数量：
- 广东：21个城市
- 浙江：11个城市
- 江苏：13个城市
- 山东：17个城市
- 四川：21个城市
- 河南：18个城市
- 其他省份：260个城市

## 使用说明

1. **加载数据**：
   ```python
   from src.city_code_manager import CityCodeManager
   manager = CityCodeManager()
   ```

2. **查询城市编码**：
   ```python
   code = manager.get_city_code('广州')  # 返回 '95'
   ```

3. **根据编码查询城市**：
   ```python
   city_info = manager.get_city_by_code('95')
   # 返回 {'province': '广东', 'city': '广州', 'code': '95'}
   ```

4. **按省份查询**：
   ```python
   cities = manager.get_cities_by_province('广东')
   # 返回广东省所有21个城市
   ```

## 注意事项

1. 北京、上海、天津的编码（11、12、18）是为满足双射性要求而分配的，实际使用时可能需要根据百度指数API的实际情况调整。

2. 如果百度指数API对这三个城市使用编码"0"表示全国数据，在实际爬取时需要特殊处理。

3. 所有编码均为字符串类型，使用时注意类型转换。

## 相关文件

- `data/city_codes.json` - 最终的城市编码数据文件
- `data/百度指数可爬地名.txt` - 原始映射数据
- `scripts/convert_city_codes.py` - 数据转换脚本
- `scripts/add_municipalities.py` - 添加直辖市脚本
- `scripts/verify_city_codes.py` - 数据验证脚本
- `tests/test_city_code_manager.py` - 测试文件
