"""基于浏览器的爬虫引擎模块

该模块使用DrissionPage控制浏览器，通过页面解析获取百度指数数据。
这种方式可以绕过API的反爬限制（10018错误）。

需求：2.1, 2.2, 2.3, 3.1, 4.1
"""

import logging
import time
import re
import yaml
from typing import Optional, List, Dict, Any
from urllib.parse import quote

from DrissionPage import ChromiumPage, ChromiumOptions

from src.city_code_manager import CityCodeManager
from src.config_manager import ConfigManager
from src.error_handler import (
    AuthenticationError,
    CityCodeError,
    ScraperError,
    NetworkError
)


class BrowserScraper:
    """基于浏览器的爬虫引擎
    
    使用DrissionPage控制Chrome浏览器，通过访问页面并解析HTML获取数据。
    """
    
    def __init__(
        self,
        config_path: str = "config.yaml",
        credentials_path: str = "credentials.yaml",
        headless: bool = True,
        city_code_manager: Optional[CityCodeManager] = None
    ):
        """初始化浏览器爬虫引擎"""
        self.logger = logging.getLogger(__name__)
        self.config_manager = ConfigManager(config_path)
        self.credentials_path = credentials_path
        self.headless = headless
        self.city_code_manager = city_code_manager or CityCodeManager()
        self._page: Optional[ChromiumPage] = None
        self._cookies_loaded = False
        self.request_delay = self.config_manager.get('scraper.request_delay', 3)
        self.logger.info("浏览器爬虫引擎初始化完成")
    
    def _load_cookies(self) -> List[Dict[str, str]]:
        """从凭证文件加载Cookie"""
        try:
            with open(self.credentials_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            full_cookie = config.get('auth', {}).get('full_cookie', '')
            if not full_cookie or full_cookie == "在此处粘贴完整的Cookie字符串":
                raise AuthenticationError("请先在credentials.yaml中填写完整Cookie")
            
            cookies = []
            for item in full_cookie.split('; '):
                if '=' in item:
                    name, value = item.split('=', 1)
                    cookies.append({'name': name, 'value': value, 'domain': '.baidu.com', 'path': '/'})
            
            self.logger.info(f"成功加载 {len(cookies)} 个Cookie")
            return cookies
        except FileNotFoundError:
            raise AuthenticationError(f"凭证文件不存在: {self.credentials_path}")
        except Exception as e:
            raise AuthenticationError(f"加载Cookie失败: {e}")
    
    def _init_browser(self) -> ChromiumPage:
        """初始化浏览器"""
        if self._page is not None:
            return self._page
        
        self.logger.info("启动浏览器...")
        co = ChromiumOptions()
        if self.headless:
            co.headless(True)
        co.set_argument('--disable-gpu')
        co.set_argument('--no-sandbox')
        co.set_argument('--disable-dev-shm-usage')
        
        self._page = ChromiumPage(co)
        return self._page
    
    def _setup_cookies(self) -> None:
        """设置Cookie到浏览器"""
        if self._cookies_loaded:
            return
        
        page = self._init_browser()
        cookies = self._load_cookies()
        
        self.logger.info("访问百度指数主页...")
        page.get('https://index.baidu.com')
        time.sleep(1)
        
        self.logger.info("设置Cookie...")
        for cookie in cookies:
            try:
                page.set.cookies(cookie)
            except:
                pass
        
        page.refresh()
        time.sleep(2)
        self._cookies_loaded = True
        self.logger.info("Cookie设置完成")

    def _build_trend_url(self, keywords: str | List[str], area: str = "0", start_date: str = None, end_date: str = None) -> str:
        """构建趋势研究页面URL
        
        Args:
            keywords: 关键词或关键词列表（最多支持5个关键词对比）
            area: 地区编码，"0"表示全国
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
        """
        # 处理关键词列表
        if isinstance(keywords, str):
            keyword_list = [keywords]
        else:
            keyword_list = keywords[:5]  # 百度指数最多支持5个关键词对比
        
        # URL编码每个关键词，然后用逗号连接
        encoded_keywords = ','.join(quote(kw) for kw in keyword_list)
        
        url = f"https://index.baidu.com/v2/main/index.html#/trend/{encoded_keywords}?words={encoded_keywords}"
        if area and area != "0":
            url += f"&area={area}"
        if start_date and end_date:
            # 百度指数使用YYYYMMDD格式的日期
            start_date_formatted = start_date.replace('-', '')
            end_date_formatted = end_date.replace('-', '')
            url += f"&startDate={start_date_formatted}&endDate={end_date_formatted}"
        return url
    
    def _extract_daily_average(self, page: ChromiumPage) -> Optional[float]:
        """从页面中提取整体日均值（单个关键词）"""
        try:
            body_text = page.ele('tag:body').text if page.ele('tag:body') else ''
            
            # 方法1: 正则表达式匹配
            match = re.search(r'整体日均值[^\d]*(\d[\d,]*)', body_text)
            if match:
                value_str = match.group(1).replace(',', '')
                return float(value_str)
            
            # 方法2: 通过CSS选择器
            try:
                overview_items = page.eles('css:.index-overview-item')
                for item in overview_items:
                    label = item.ele('css:.index-overview-item-label')
                    value = item.ele('css:.index-overview-item-value')
                    if label and value and '日均值' in label.text:
                        value_str = value.text.replace(',', '')
                        return float(value_str)
            except:
                pass
            
            return None
        except Exception as e:
            self.logger.error(f"提取日均值失败: {e}")
            return None
    
    def _extract_multiple_daily_averages(self, page: ChromiumPage, keywords: List[str]) -> Dict[str, Optional[float]]:
        """从页面中提取多个关键词的整体日均值
        
        百度指数多关键词对比页面有一个表格，显示每个关键词的独立日均值。
        表格结构：关键词 | 整体日均值 | 移动日均值 | 整体同比 | 整体环比 | 移动同比 | 移动环比
        
        Args:
            page: 浏览器页面对象
            keywords: 关键词列表
            
        Returns:
            字典，键为关键词，值为日均值
            
        Raises:
            ScraperError: 当检测到反爬机制时抛出异常
        """
        results = {kw: None for kw in keywords}
        
        try:
            # 首先检查是否触发反爬机制
            body_text = page.ele('tag:body').text if page.ele('tag:body') else ''
            
            # 反爬检测：检查是否出现"暂无数据"但没有实际数据
            if '暂无数据' in body_text or '没有找到' in body_text:
                # 检查是否真的没有数据表格
                table = page.ele('css:.veui-table')
                if not table:
                    # 可能是反爬，但也可能真的没数据，继续检查
                    # 如果页面上有"数据范围"等正常元素，说明是真的没数据
                    # 如果连这些元素都没有，可能是反爬
                    if '数据范围' not in body_text and '趋势研究' not in body_text:
                        self.logger.error("⚠️ 检测到可能的反爬机制：页面显示暂无数据且缺少正常页面元素")
                        raise ScraperError("检测到反爬机制，请稍后重试或更新Cookie")
            
            # 方法1: 从veui表格中提取数据（最可靠的方法）
            table = page.ele('css:.veui-table')
            if table:
                # 检查表头是否包含"整体日均值"
                headers = table.eles('css:th')
                header_texts = [h.text for h in headers]
                
                if '整体日均值' in header_texts:
                    self.logger.debug("找到日均值表格，开始提取数据")
                    
                    # 查找tbody中的所有行
                    rows = table.eles('css:tbody tr')
                    self.logger.debug(f"表格中有 {len(rows)} 行数据")
                    
                    for row in rows:
                        cells = row.eles('css:td')
                        if cells and len(cells) >= 2:
                            # 第一列是关键词（可能在.text.textdot元素中）
                            kw_cell = cells[0]
                            try:
                                label = kw_cell.ele('css:.text.textdot')
                                keyword = label.text.strip() if label else kw_cell.text.strip()
                            except:
                                keyword = kw_cell.text.strip()
                            
                            # 第二列是整体日均值
                            value_text = cells[1].text.strip() if len(cells) > 1 else '0'
                            value_text = value_text.replace(',', '')
                            try:
                                value = float(value_text)
                            except:
                                value = 0.0
                            
                            # 匹配关键词
                            for kw in keywords:
                                if kw == keyword or kw in keyword:
                                    results[kw] = value
                                    self.logger.debug(f"从表格提取: {kw} = {value}")
                                    break
                    
                    # 检查是否所有关键词都提取到了
                    if all(v is not None for v in results.values()):
                        return results
            
            # 方法2: 备用 - 通过正则表达式从页面文本中提取
            if any(v is None for v in results.values()):
                # 尝试查找所有日均值
                all_matches = re.findall(r'整体日均值[^\d]*(\d[\d,]*)', body_text)
                self.logger.debug(f"正则匹配到 {len(all_matches)} 个日均值")
                
                # 如果匹配数量与关键词数量一致，按顺序对应
                if len(all_matches) == len(keywords):
                    for i, kw in enumerate(keywords):
                        if results[kw] is None:
                            value_str = all_matches[i].replace(',', '')
                            results[kw] = float(value_str)
                            self.logger.debug(f"按顺序匹配: {kw} = {results[kw]}")
                elif len(all_matches) == 1 and len(keywords) == 1:
                    # 单个关键词
                    value_str = all_matches[0].replace(',', '')
                    results[keywords[0]] = float(value_str)
            
            # 检查是否有"暂无数据"
            for kw in keywords:
                if results[kw] is None:
                    if '暂无数据' in body_text or '没有找到' in body_text:
                        results[kw] = 0.0
                        self.logger.debug(f"关键词 {kw} 暂无数据，设为0")
            
            return results
            
        except ScraperError:
            # 重新抛出ScraperError
            raise
        except Exception as e:
            self.logger.error(f"提取多关键词日均值失败: {e}")
            return results
    
    def _check_login_status(self, page: ChromiumPage) -> bool:
        """检查登录状态"""
        try:
            html = page.html
            if '请登录' in html or '登录百度' in html:
                return False
            body_text = page.ele('tag:body').text if page.ele('tag:body') else ''
            # 检查是否有用户相关元素
            if '退出' in body_text or '我的指数' in body_text:
                return True
            return True  # 默认认为已登录
        except:
            return False
    
    # 省份名称到Vue组件省份代码的映射
    # 这些代码是百度指数Vue组件内部使用的，与城市编码不同
    PROVINCE_CODE_MAP = {
        '北京': '911', '上海': '910', '天津': '923', '重庆': '904',
        '山东': '901', '贵州': '902', '江西': '903', '内蒙古': '905',
        '湖北': '906', '辽宁': '907', '湖南': '908', '福建': '909',
        '广西': '912', '广东': '913', '四川': '914', '云南': '915',
        '江苏': '916', '浙江': '917', '青海': '918', '宁夏': '919',
        '河北': '920', '黑龙江': '921', '吉林': '922', '陕西': '924',
        '甘肃': '925', '新疆': '926', '河南': '927', '安徽': '928',
        '山西': '929', '海南': '930', '台湾': '931', '西藏': '932',
        '香港': '933', '澳门': '934'
    }
    
    def _select_area_via_js(self, page: ChromiumPage, city_name: str, city_code: str, province_name: str = None) -> bool:
        """通过JavaScript调用Vue组件方法选择地区
        
        这种方式比UI点击更稳定，通过调用Vue组件的selectProvince和selectCity方法来选择地区。
        为了模拟正常用户行为，会先点击按钮打开面板，然后再调用JS方法。
        
        Args:
            page: 浏览器页面对象
            city_name: 城市名称（如"广州"、"北京"）
            city_code: 城市编码（如"95"表示广州）
            province_name: 省份名称（如"广东"），直辖市时与city_name相同
            
        Returns:
            是否成功选择地区
        """
        try:
            self.logger.info(f"开始通过JS选择地区: {city_name} (code={city_code})")
            
            # 如果是全国，不需要选择
            if city_name == "全国" or city_code == "0":
                self.logger.info("目标地区是全国，无需选择")
                return True
            
            # 首先检查是否已经选择了目标城市
            for btn in page.eles('tag:button'):
                btn_text = btn.text.strip()
                if city_name in btn_text:
                    self.logger.info(f"已经选择了目标城市: {btn_text}")
                    return True
            
            # 查找并点击地区按钮（模拟正常用户行为，避免反爬）
            area_btn = None
            for btn in page.eles('tag:button'):
                btn_text = btn.text.strip()
                if btn_text == '全国' or ' - ' in btn_text or btn_text in ["北京", "上海", "天津", "重庆"]:
                    area_btn = btn
                    break
            
            if not area_btn:
                self.logger.warning("未找到地区选择按钮")
                return False
            
            # 点击按钮打开面板（模拟用户行为）
            area_btn.click()
            time.sleep(2)
            
            # 直辖市列表
            municipalities = ["北京", "上海", "天津", "重庆"]
            
            # 确定省份代码
            if city_name in municipalities:
                # 直辖市：省份名就是城市名
                province_for_code = city_name
            else:
                province_for_code = province_name
            
            if not province_for_code or province_for_code not in self.PROVINCE_CODE_MAP:
                self.logger.warning(f"未找到省份代码: {province_for_code}")
                return False
            
            province_code = self.PROVINCE_CODE_MAP[province_for_code]
            
            # 使用Vue组件方法选择省份
            if city_name in municipalities:
                # 直辖市：只需要选择省份
                js_code = f'''
                return (function() {{
                    var region = document.querySelector('.index-region');
                    if (region && region.__vue__) {{
                        var vue = region.__vue__;
                        var provinceItem = {{label: '{city_name}', value: '{province_code}'}};
                        if (vue.selectProvince) {{
                            vue.selectProvince(provinceItem);
                            return {{success: true, type: 'municipality'}};
                        }}
                    }}
                    return {{success: false, error: 'Vue method not found'}};
                }})();
                '''
                result = page.run_js(js_code)
                
                if result and result.get('success'):
                    time.sleep(1)  # 等待数据刷新
                    self.logger.info(f"已通过JS选择直辖市: {city_name}")
                    return True
                else:
                    self.logger.warning(f"JS选择直辖市失败: {result}")
                    return False
            else:
                # 非直辖市：先选择省份，再选择城市
                # 步骤1: 选择省份
                js_code = f'''
                return (function() {{
                    var region = document.querySelector('.index-region');
                    if (region && region.__vue__) {{
                        var vue = region.__vue__;
                        var provinceItem = {{label: '{province_name}', value: '{province_code}'}};
                        if (vue.selectProvince) {{
                            vue.selectProvince(provinceItem);
                            return {{success: true, type: 'province'}};
                        }}
                    }}
                    return {{success: false, error: 'Vue method not found'}};
                }})();
                '''
                result = page.run_js(js_code)
                
                if not result or not result.get('success'):
                    self.logger.warning(f"JS选择省份失败: {result}")
                    return False
                
                time.sleep(1)  # 等待城市列表加载
                
                # 步骤2: 选择城市
                js_code = f'''
                return (function() {{
                    var region = document.querySelector('.index-region');
                    if (region && region.__vue__) {{
                        var vue = region.__vue__;
                        var cityItem = {{label: '{city_name}', value: '{city_code}'}};
                        if (vue.selectCity) {{
                            vue.selectCity(cityItem);
                            return {{success: true, type: 'city'}};
                        }}
                    }}
                    return {{success: false, error: 'Vue method not found'}};
                }})();
                '''
                result = page.run_js(js_code)
                
                if result and result.get('success'):
                    time.sleep(1)  # 等待数据刷新
                    self.logger.info(f"已通过JS选择城市: {province_name} - {city_name}")
                    return True
                else:
                    self.logger.warning(f"JS选择城市失败: {result}")
                    return False
                    
        except Exception as e:
            self.logger.warning(f"通过JS选择地区失败: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())
            return False
    
    def _select_area_via_ui(self, page: ChromiumPage, city_name: str, province_name: str = None, city_code: str = None) -> bool:
        """通过页面UI选择地区
        
        百度指数的URL参数（area）在多关键词模式下不生效，必须通过UI选择地区。
        优先使用JS方法（更稳定），失败时回退到UI点击。
        
        Args:
            page: 浏览器页面对象
            city_name: 城市名称（如"广州"、"北京"）
            province_name: 省份名称（如"广东"），如果城市是直辖市则不需要
            city_code: 城市编码（可选，用于JS方法）
            
        Returns:
            是否成功选择地区
        """
        try:
            self.logger.info(f"开始选择地区: {city_name}")
            
            # 如果是全国，不需要选择
            if city_name == "全国":
                self.logger.info("目标地区是全国，无需选择")
                return True
            
            # 首先检查是否已经选择了目标城市
            for btn in page.eles('tag:button'):
                btn_text = btn.text.strip()
                if city_name in btn_text:
                    self.logger.info(f"已经选择了目标城市: {btn_text}")
                    return True
            
            # 优先使用JS方法（更稳定）
            if city_code:
                js_success = self._select_area_via_js(page, city_name, city_code, province_name)
                if js_success:
                    return True
                self.logger.info("JS方法失败，回退到UI点击方法")
            
            # 回退到UI点击方法
            return self._select_area_via_ui_click(page, city_name, province_name)
                        
        except Exception as e:
            self.logger.warning(f"选择地区失败: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())
            return False
    
    def _select_area_via_ui_click(self, page: ChromiumPage, city_name: str, province_name: str = None) -> bool:
        """通过UI点击选择地区（备用方法）
        
        Args:
            page: 浏览器页面对象
            city_name: 城市名称
            province_name: 省份名称
            
        Returns:
            是否成功选择地区
        """
        try:
            # 查找地区选择按钮
            area_btn = None
            all_buttons = page.eles('tag:button')
            
            for btn in all_buttons:
                btn_text = btn.text.strip()
                if btn_text == '全国' or ' - ' in btn_text or btn_text in ["北京", "上海", "天津", "重庆"]:
                    area_btn = btn
                    self.logger.info(f"找到地区按钮: {btn_text}")
                    break
            
            if not area_btn:
                self.logger.warning("未找到地区选择按钮")
                return False
            
            # 点击地区按钮打开选择面板
            area_btn.click()
            time.sleep(3)
            
            # 直辖市列表
            municipalities = ["北京", "上海", "天津", "重庆"]
            
            if city_name in municipalities:
                # 直辖市：直接点击城市名
                city_elem = None
                for attempt in range(3):
                    city_elem = page.ele(f'text:{city_name}')
                    if city_elem:
                        break
                    time.sleep(1)
                
                if city_elem:
                    city_elem.click()
                    time.sleep(2)
                    self.logger.info(f"已选择直辖市: {city_name}")
                    return True
                else:
                    self.logger.warning(f"未找到直辖市: {city_name}")
                    return False
            else:
                # 非直辖市：先选择省份，再选择城市
                if province_name:
                    province_elem = None
                    for attempt in range(3):
                        province_elem = page.ele(f'text:{province_name}')
                        if province_elem:
                            break
                        time.sleep(1)
                    
                    if province_elem:
                        province_elem.click()
                        time.sleep(2)
                        self.logger.info(f"已点击省份: {province_name}")
                        
                        city_elem = None
                        for attempt in range(3):
                            city_elem = page.ele(f'text:{city_name}')
                            if city_elem:
                                break
                            time.sleep(1)
                        
                        if city_elem:
                            city_elem.click()
                            time.sleep(2)
                            self.logger.info(f"已选择城市: {city_name}")
                            return True
                    if city_elem:
                        city_elem.click()
                        time.sleep(2)
                        self.logger.info(f"已选择城市: {city_name}")
                        return True
                    else:
                        self.logger.warning(f"未找到城市: {city_name}")
                        return False
                        
        except Exception as e:
            self.logger.warning(f"通过UI点击选择地区失败: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())
            return False
    
    def _set_date_range_via_vue(self, page: ChromiumPage, year: int) -> bool:
        """通过Vue实例直接设置日期范围（快速方法）
        
        直接操作Vue组件实例来设置日期，比UI点击快10-20倍。
        根据探测结果，需要：
        1. 设置Vue实例的日期属性
        2. 调用submit()方法提交更改
        3. 等待数据刷新
        
        Args:
            page: 浏览器页面对象
            year: 目标年份
            
        Returns:
            是否成功设置日期范围
        """
        try:
            start_date = f"{year}-01-01"
            end_date = f"{year}-12-31"
            
            self.logger.info(f"通过Vue直接设置日期: {year}年")
            
            js_code = f'''
            return (function() {{
                var picker = document.querySelector('.index-date-range-picker');
                if (!picker || !picker.__vue__) {{
                    return {{success: false, error: 'Vue实例不存在'}};
                }}
                
                var vue = picker.__vue__;
                
                try {{
                    // 方法1: 设置日期属性
                    vue.start = '{start_date}';
                    vue.end = '{end_date}';
                    
                    // 方法2: 同时设置其他可能的属性
                    if (vue.selectedRange !== undefined) {{
                        vue.selectedRange = ['{start_date}', '{end_date}'];
                    }}
                    if (vue.value !== undefined) {{
                        vue.value = ['{start_date}', '{end_date}'];
                    }}
                    if (vue.model !== undefined) {{
                        vue.model = ['{start_date}', '{end_date}'];
                    }}
                    
                    // 方法3: 调用submit方法提交更改（关键！）
                    if (typeof vue.submit === 'function') {{
                        vue.submit();
                    }}
                    
                    // 方法4: 触发change事件
                    if (vue.$emit) {{
                        vue.$emit('change', ['{start_date}', '{end_date}']);
                    }}
                    
                    // 方法5: 强制Vue更新
                    if (vue.$forceUpdate) {{
                        vue.$forceUpdate();
                    }}
                    
                    return {{
                        success: true,
                        method: 'vue_direct',
                        finalState: {{
                            start: vue.start,
                            end: vue.end
                        }}
                    }};
                }} catch(e) {{
                    return {{success: false, error: e.message}};
                }}
            }})();
            '''
            
            result = page.run_js(js_code)
            
            if result and result.get('success'):
                self.logger.info(f"✓ Vue直接设置成功: {year}年")
                time.sleep(0.5)  # 短暂等待数据刷新
                return True
            else:
                error_msg = result.get('error', '未知错误') if result else '无返回结果'
                self.logger.warning(f"Vue直接设置失败: {error_msg}")
                return False
                
        except Exception as e:
            self.logger.warning(f"Vue直接设置异常: {e}")
            return False
    
    def _set_date_range(self, page: ChromiumPage, year: int) -> bool:
        """设置日期范围（智能方法选择）
        
        优先使用Vue直接设置（快速），失败时回退到UI点击（慢但稳定）
        
        Args:
            page: 浏览器页面对象
            year: 目标年份
            
        Returns:
            是否成功设置日期范围
            
        Raises:
            ScraperError: 当Vue和UI方法都失败时，表示可能触发反爬机制
        """
        # 方法1: 优先尝试Vue直接设置（快速）
        if self._set_date_range_via_vue(page, year):
            return True
        
        # 方法2: 回退到UI点击方法（慢但稳定）
        self.logger.warning("Vue方法失败，回退到UI点击方法")
        ui_success = self._set_date_range_via_ui(page, year)
        
        # 新增：如果两个方法都失败，这是反爬的强烈信号
        if not ui_success:
            self.logger.error("⚠️ Vue和UI方法都失败 - 可能触发反爬机制")
            raise ScraperError("日期设置失败，可能触发反爬机制。请等待30分钟后更新Cookie并重试。")
        
        return True
    
    def _set_date_range_via_ui(self, page: ChromiumPage, year: int) -> bool:
        """通过页面UI设置日期范围
        
        百度指数使用veui组件库的日期选择器，需要通过点击日历来选择日期
        
        Args:
            page: 浏览器页面对象
            year: 目标年份
            
        Returns:
            是否成功设置日期范围
        """
        try:
            self.logger.info(f"开始通过UI设置日期范围: {year}年")
            
            # 步骤1: 点击日期选择器打开下拉菜单
            # 尝试多次查找日期选择器
            date_picker = None
            for attempt in range(3):
                date_picker = page.ele('css:.index-date-range-picker')
                if date_picker:
                    break
                time.sleep(1)
            
            if not date_picker:
                self.logger.warning("未找到日期选择器元素")
                return False
            
            # 滚动到日期选择器可见
            try:
                page.run_js('arguments[0].scrollIntoView({block: "center"});', date_picker)
                time.sleep(1)
            except:
                pass
            
            # 尝试点击日期选择器
            try:
                date_picker.click()
            except Exception as e:
                self.logger.warning(f"点击日期选择器失败: {e}")
                # 尝试使用JavaScript点击
                try:
                    page.run_js('arguments[0].click();', date_picker)
                except:
                    return False
            
            time.sleep(2)  # 等待下拉菜单出现
            
            # 步骤2: 点击"自定义时间"选项
            custom_time_option = page.ele('text:自定义时间')
            if custom_time_option:
                custom_time_option.click()
                time.sleep(2)  # 等待日历面板出现
                self.logger.info("已点击'自定义时间'选项")
            else:
                self.logger.warning("未找到'自定义时间'选项")
                return False
            
            # 步骤3: 查找overlay面板
            overlay = page.ele('css:.index-date-range-picker-overlay-box')
            if not overlay:
                self.logger.warning("未找到日期选择器overlay面板")
                return False
            
            # 步骤4: 设置起始日期
            # 点击起始日期面板激活它
            start_panel = overlay.ele('css:.date-panel.active') or overlay.ele('css:.date-panel')
            if start_panel:
                try:
                    start_panel.click()
                    time.sleep(0.5)
                except:
                    pass
            
            # 在左侧日历中选择起始日期 (1月1日)
            calendars = overlay.eles('css:.veui-calendar')
            self.logger.info(f"找到 {len(calendars)} 个日历面板")
            
            if calendars and len(calendars) >= 1:
                left_calendar = calendars[0]
                
                # 选择年份和月份
                if not self._navigate_calendar_to_date(left_calendar, year, 1, 1):
                    self.logger.warning("设置起始日期失败")
            
            time.sleep(1)
            
            # 步骤5: 设置结束日期
            # 点击结束日期面板激活它
            date_panels = overlay.eles('css:.date-panel')
            if date_panels and len(date_panels) >= 2:
                end_panel = date_panels[1]
                try:
                    end_panel.click()
                    time.sleep(0.5)
                except:
                    pass
            
            # 重新获取日历元素
            calendars = overlay.eles('css:.veui-calendar')
            if calendars and len(calendars) >= 2:
                right_calendar = calendars[1]
                
                # 选择年份和月份
                if not self._navigate_calendar_to_date(right_calendar, year, 12, 31):
                    self.logger.warning("设置结束日期失败")
            
            time.sleep(1)
            
            # 步骤6: 点击确定按钮
            # 尝试多种方式查找和点击确定按钮
            confirm_btn = None
            
            # 方法1: 通过CSS类名查找
            confirm_btn = overlay.ele('css:.primary')
            if not confirm_btn:
                # 方法2: 通过文本查找
                confirm_btn = overlay.ele('text:确定')
            if not confirm_btn:
                # 方法3: 通过按钮标签查找
                buttons = overlay.eles('tag:button')
                for btn in buttons:
                    if '确定' in btn.text or 'primary' in (btn.attr('class') or ''):
                        confirm_btn = btn
                        break
            
            if confirm_btn:
                # 尝试多次点击
                for attempt in range(3):
                    try:
                        # 滚动到按钮可见
                        page.run_js('arguments[0].scrollIntoView({block: "center"});', confirm_btn)
                        time.sleep(0.5)
                        
                        # 尝试点击
                        confirm_btn.click()
                        time.sleep(2)
                        self.logger.info(f"已点击确定按钮，日期范围设置为 {year}年")
                        return True
                    except Exception as e:
                        self.logger.warning(f"点击确定按钮失败（尝试 {attempt + 1}/3）: {e}")
                        if attempt < 2:
                            time.sleep(1)
                            # 尝试使用JavaScript点击
                            try:
                                page.run_js('arguments[0].click();', confirm_btn)
                                time.sleep(2)
                                self.logger.info(f"通过JS点击确定按钮，日期范围设置为 {year}年")
                                return True
                            except Exception as e2:
                                self.logger.warning(f"JS点击也失败: {e2}")
                
                return False
            else:
                self.logger.warning("未找到确定按钮")
                return False
                
        except Exception as e:
            self.logger.warning(f"通过UI设置日期范围失败: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())
            return False
    
    def _navigate_calendar_to_date(self, calendar, year: int, month: int, day: int) -> bool:
        """导航日历到指定日期并选择
        
        使用aria-label属性定位年份和月份导航按钮，这是veui日历组件的标准方式。
        """
        try:
            # 获取当前显示的年份
            year_select = calendar.ele('css:.veui-calendar-select')
            if not year_select:
                self.logger.warning("未找到年份选择器")
                return False
            
            current_text = year_select.text
            self.logger.info(f"当前日历显示: {current_text}")
            
            # 解析当前年份
            year_match = re.search(r'(\d{4})', current_text)
            if year_match:
                current_year = int(year_match.group(1))
            else:
                current_year = 2026
            
            self.logger.info(f"当前年份: {current_year}, 目标年份: {year}")
            
            # 如果需要切换年份，使用aria-label定位按钮
            year_diff = current_year - year
            if year_diff > 0:
                # 需要往前翻年份（目标年份 < 当前年份）
                self.logger.info(f"需要往前翻 {year_diff} 年")
                
                # 使用aria-label="上一年"定位按钮
                prev_year_btn = calendar.ele('css:button[aria-label="上一年"]')
                if prev_year_btn:
                    for i in range(year_diff):
                        try:
                            prev_year_btn.click()
                            time.sleep(0.3)
                            self.logger.info(f"点击'上一年'按钮 {i+1}/{year_diff}")
                        except Exception as e:
                            self.logger.warning(f"点击'上一年'按钮失败: {e}")
                            # 尝试使用JavaScript点击
                            try:
                                page = calendar.page
                                page.run_js('arguments[0].click();', prev_year_btn)
                                time.sleep(0.3)
                            except:
                                pass
                else:
                    self.logger.warning("未找到'上一年'按钮")
                    
            elif year_diff < 0:
                # 需要往后翻年份（目标年份 > 当前年份）
                years_to_advance = abs(year_diff)
                self.logger.info(f"需要往后翻 {years_to_advance} 年")
                
                # 使用aria-label="下一年"定位按钮
                next_year_btn = calendar.ele('css:button[aria-label="下一年"]')
                if next_year_btn:
                    for i in range(years_to_advance):
                        try:
                            next_year_btn.click()
                            time.sleep(0.3)
                            self.logger.info(f"点击'下一年'按钮 {i+1}/{years_to_advance}")
                        except Exception as e:
                            self.logger.warning(f"点击'下一年'按钮失败: {e}")
                            # 尝试使用JavaScript点击
                            try:
                                page = calendar.page
                                page.run_js('arguments[0].click();', next_year_btn)
                                time.sleep(0.3)
                            except:
                                pass
                else:
                    self.logger.warning("未找到'下一年'按钮")
            
            # 切换月份
            # 获取当前月份
            month_selects = calendar.eles('css:.veui-calendar-select')
            if len(month_selects) >= 2:
                month_select = month_selects[1]  # 第二个是月份
                current_month_text = month_select.text
                month_match = re.search(r'(\d+)', current_month_text)
                if month_match:
                    current_month = int(month_match.group(1))
                else:
                    current_month = 1
                
                month_diff = current_month - month
                if month_diff > 0:
                    # 需要往前翻月份
                    self.logger.info(f"需要往前翻 {month_diff} 个月: {current_month} -> {month}")
                    prev_month_btn = calendar.ele('css:button[aria-label="上个月"]')
                    if prev_month_btn:
                        for i in range(month_diff):
                            try:
                                prev_month_btn.click()
                                time.sleep(0.2)
                            except:
                                pass
                elif month_diff < 0:
                    # 需要往后翻月份
                    months_to_advance = abs(month_diff)
                    self.logger.info(f"需要往后翻 {months_to_advance} 个月: {current_month} -> {month}")
                    next_month_btn = calendar.ele('css:button[aria-label="下个月"]')
                    if next_month_btn:
                        for i in range(months_to_advance):
                            try:
                                next_month_btn.click()
                                time.sleep(0.2)
                            except:
                                pass
            
            time.sleep(0.5)
            
            # 选择日期
            return self._select_day_in_veui_calendar(calendar, day)
            
        except Exception as e:
            self.logger.warning(f"导航日历失败: {e}")
            return False
    
    def _select_day_in_veui_calendar(self, calendar, day: int) -> bool:
        """在veui日历中选择日期"""
        try:
            # 查找日期单元格
            day_cells = calendar.eles('css:.veui-calendar-day')
            self.logger.info(f"找到 {len(day_cells)} 个日期单元格")
            
            for cell in day_cells:
                cell_text = cell.text.strip()
                if cell_text == str(day):
                    # 检查是否是当前月份的日期（不是灰色的）
                    cell_class = cell.attr('class') or ''
                    if 'aux' not in cell_class and 'disabled' not in cell_class:
                        try:
                            cell.click()
                            time.sleep(0.3)
                            self.logger.info(f"已选择日期: {day}")
                            return True
                        except Exception as e:
                            # 尝试使用JavaScript点击
                            try:
                                page = calendar.page
                                page.run_js('arguments[0].click();', cell)
                                time.sleep(0.3)
                                self.logger.info(f"通过JS选择日期: {day}")
                                return True
                            except:
                                pass
            
            self.logger.warning(f"未找到可点击的日期 {day}")
            return False
        except Exception as e:
            self.logger.warning(f"选择日期失败: {e}")
            return False

    def fetch_annual_average(self, keyword: str, city_code: str, year: int) -> float:
        """获取指定关键词在指定城市和年份的年度日均值
        
        Args:
            keyword: 关键词
            city_code: 城市编码（"0"表示全国）
            year: 年份
            
        Returns:
            年度日均值
        """
        self._setup_cookies()
        page = self._page
        
        encoded_keyword = quote(keyword)
        
        # 构建基础URL（不带日期参数，因为URL参数不生效）
        url = f"https://index.baidu.com/v2/main/index.html#/trend/{encoded_keyword}?words={encoded_keyword}"
        if city_code and city_code != "0":
            url += f"&area={city_code}"
        
        self.logger.info(f"访问页面: keyword={keyword}, city_code={city_code}, year={year}")
        self.logger.debug(f"URL: {url}")
        
        # 访问页面
        page.get(url)
        time.sleep(self.request_delay + 2)  # 等待页面加载
        
        # 检查登录状态
        if not self._check_login_status(page):
            raise AuthenticationError("未登录或Cookie已失效")
        
        # 通过智能方法设置日期范围（优先Vue，回退UI）
        # 注意：如果两个方法都失败，会抛出ScraperError
        self._set_date_range(page, year)
        self.logger.info(f"日期范围已设置为 {year}年")
        time.sleep(1)  # 等待数据刷新（Vue方法更快，减少等待时间）
        
        # 验证日期是否正确设置
        body_text = page.ele('tag:body').text if page.ele('tag:body') else ''
        
        # 检查页面显示的日期范围
        date_match = re.search(r'(\d{4})-(\d{2})-(\d{2})\s*~\s*(\d{4})-(\d{2})-(\d{2})', body_text)
        if date_match:
            displayed_start_year = date_match.group(1)
            displayed_end_year = date_match.group(4)
            self.logger.info(f"页面显示的日期范围: {date_match.group(0)}")
            if displayed_start_year != str(year) or displayed_end_year != str(year):
                self.logger.warning(f"日期范围可能未正确设置，期望{year}年，实际显示{displayed_start_year}~{displayed_end_year}")
        
        # 提取日均值
        daily_average = self._extract_daily_average(page)
        
        if daily_average is None:
            if '暂无数据' in body_text or '没有找到' in body_text:
                self.logger.warning(f"关键词 {keyword} 在 {year} 年无数据")
                return 0.0
            raise ScraperError(f"无法提取日均值: keyword={keyword}, year={year}")
        
        self.logger.info(f"成功获取: keyword={keyword}, city_code={city_code}, year={year}, daily_average={daily_average}")
        return daily_average
    
    def fetch_multiple_keywords_annual_average(
        self, 
        keywords: List[str], 
        city_code: str, 
        year: int,
        city_name: str = None,
        province_name: str = None
    ) -> Dict[str, float]:
        """同时获取多个关键词在指定城市和年份的年度日均值
        
        利用百度指数的关键词对比功能，一次请求获取多个关键词的数据，
        大大提高爬取效率。最多支持5个关键词同时对比。
        
        注意：百度指数的URL参数（area和startDate/endDate）在多关键词模式下不生效，
        必须通过UI操作来选择地区和设置日期。
        
        Args:
            keywords: 关键词列表（最多5个）
            city_code: 城市编码（"0"表示全国）
            year: 年份
            city_name: 城市名称（用于UI选择地区）
            province_name: 省份名称（用于UI选择地区）
            
        Returns:
            字典，键为关键词，值为年度日均值
        """
        if not keywords:
            return {}
        
        # 百度指数最多支持5个关键词对比
        keywords = keywords[:5]
        
        self._setup_cookies()
        page = self._page
        
        # 构建多关键词URL（不带地区和日期参数，因为URL参数不生效）
        url = self._build_trend_url(keywords)
        
        self.logger.info(f"访问多关键词页面: keywords={keywords}, city_code={city_code}, year={year}")
        self.logger.debug(f"URL: {url}")
        
        # 访问页面
        page.get(url)
        time.sleep(self.request_delay + 2)  # 等待页面加载
        
        # 检查登录状态
        if not self._check_login_status(page):
            raise AuthenticationError("未登录或Cookie已失效")
        
        # 步骤1: 通过UI选择地区（如果不是全国）
        if city_code != "0" and city_name:
            area_set_success = self._select_area_via_ui(page, city_name, province_name, city_code)
            if area_set_success:
                self.logger.info(f"地区已设置为: {city_name}")
                time.sleep(3)  # 等待数据刷新和页面稳定
            else:
                self.logger.warning(f"地区设置失败: {city_name}")
        
        # 步骤2: 通过智能方法设置日期范围（优先Vue，回退UI）
        # 注意：如果两个方法都失败，会抛出ScraperError
        # 等待页面稳定后再设置日期
        time.sleep(1)
        self._set_date_range(page, year)
        self.logger.info(f"日期范围已设置为 {year}年")
        time.sleep(1)  # 等待数据刷新
        
        # 提取多个关键词的日均值
        results = self._extract_multiple_daily_averages(page, keywords)
        
        # 记录结果
        for kw, value in results.items():
            if value is not None:
                self.logger.info(f"成功获取: keyword={kw}, city_code={city_code}, year={year}, daily_average={value}")
            else:
                self.logger.warning(f"未能获取: keyword={kw}, city_code={city_code}, year={year}")
                results[kw] = 0.0  # 设置默认值
        
        return results
    
    def _switch_year_and_extract(self, keywords: List[str], year: int) -> Dict[str, float]:
        """在当前页面上切换年份并提取数据（不重新加载页面）
        
        这个方法假设页面已经加载了正确的关键词和城市，只需要切换年份。
        比重新加载页面更高效。
        
        Args:
            keywords: 关键词列表
            year: 目标年份
            
        Returns:
            字典，键为关键词，值为年度日均值
        """
        page = self._page
        if not page:
            raise ScraperError("浏览器未初始化")
        
        # 通过智能方法设置日期范围（优先Vue，回退UI）
        # 注意：如果两个方法都失败，会抛出ScraperError
        self._set_date_range(page, year)
        self.logger.info(f"日期范围已切换为 {year}年")
        time.sleep(1)  # 等待数据刷新
        
        # 提取多个关键词的日均值
        results = self._extract_multiple_daily_averages(page, keywords)
        
        # 设置默认值
        for kw in keywords:
            if results.get(kw) is None:
                results[kw] = 0.0
        
        return results
    
    def _switch_year_and_extract_single(self, keyword: str, year: int) -> float:
        """在当前页面上切换年份并提取单个关键词的数据（不重新加载页面）
        
        这个方法假设页面已经加载了正确的关键词和城市，只需要切换年份。
        比重新加载页面更高效。
        
        Args:
            keyword: 关键词
            year: 目标年份
            
        Returns:
            年度日均值
        """
        page = self._page
        if not page:
            raise ScraperError("浏览器未初始化")
        
        # 通过智能方法设置日期范围（优先Vue，回退UI）
        # 注意：如果两个方法都失败，会抛出ScraperError
        self._set_date_range(page, year)
        self.logger.info(f"日期范围已切换为 {year}年")
        time.sleep(1)  # 等待数据刷新
        
        # 提取日均值
        daily_average = self._extract_daily_average(page)
        
        if daily_average is None:
            body_text = page.ele('tag:body').text if page.ele('tag:body') else ''
            if '暂无数据' in body_text or '没有找到' in body_text:
                self.logger.warning(f"关键词 {keyword} 在 {year} 年无数据")
                return 0.0
            raise ScraperError(f"无法提取日均值: keyword={keyword}, year={year}")
        
        return daily_average
    
    def _try_preset_time_range(self, page: ChromiumPage, year: int) -> bool:
        """尝试使用预设时间范围
        
        百度指数有一些预设的时间范围选项，如"近一年"、"近三年"等
        """
        try:
            # 点击日期选择器
            date_picker = page.ele('css:.index-date-range-picker')
            if date_picker:
                date_picker.click()
                time.sleep(1)
                
                # 查找预设选项
                current_year = 2026  # 当前年份
                years_diff = current_year - year
                
                if years_diff == 0:
                    # 今年 - 尝试选择"近一年"
                    preset = page.ele('text:近一年') or page.ele('text:最近一年')
                elif years_diff == 1:
                    # 去年
                    preset = page.ele('text:近两年') or page.ele('text:最近两年')
                elif years_diff == 2:
                    # 前年
                    preset = page.ele('text:近三年') or page.ele('text:最近三年')
                else:
                    preset = None
                
                if preset:
                    preset.click()
                    time.sleep(1)
                    return True
            
            return False
        except Exception as e:
            self.logger.warning(f"预设时间范围选择失败: {e}")
            return False
    
    def fetch_by_city_name(self, keyword: str, city_name: str, year: int) -> Dict[str, Any]:
        """根据城市名称获取年度日均值"""
        try:
            if city_name == "全国":
                city_code = "0"
                province = ""
            else:
                city_code = self.city_code_manager.get_city_code(city_name)
                city_info = self.city_code_manager.get_city_by_code(city_code)
                province = city_info.get('province', '') if city_info else ''
            
            daily_average = self.fetch_annual_average(keyword, city_code, year)
            
            return {
                'keyword': keyword,
                'city': city_name,
                'city_code': city_code,
                'province': province,
                'year': year,
                'daily_average': daily_average
            }
        except CityCodeError:
            self.logger.error(f"城市名称不存在: {city_name}")
            raise
        except Exception as e:
            self.logger.error(f"爬取失败: {e}")
            raise

    def fetch_multiple_cities(self, keyword: str, city_names: List[str], year: int) -> List[Dict[str, Any]]:
        """批量爬取多个城市的数据"""
        results = []
        for city_name in city_names:
            try:
                result = self.fetch_by_city_name(keyword, city_name, year)
                results.append(result)
            except Exception as e:
                self.logger.error(f"爬取城市 {city_name} 失败: {e}")
                results.append({
                    'keyword': keyword, 'city': city_name, 'city_code': '', 'province': '',
                    'year': year, 'daily_average': None, 'error': str(e)
                })
            time.sleep(self.request_delay)
        return results
    
    def fetch_multiple_years(self, keyword: str, city_code: str, years: List[int]) -> List[Dict[str, Any]]:
        """批量爬取多个年份的数据"""
        results = []
        city_info = self.city_code_manager.get_city_by_code(city_code) if city_code != "0" else None
        city_name = city_info.get('city', '全国') if city_info else '全国'
        province = city_info.get('province', '') if city_info else ''
        
        for year in years:
            try:
                daily_average = self.fetch_annual_average(keyword, city_code, year)
                results.append({
                    'keyword': keyword, 'city': city_name, 'city_code': city_code,
                    'province': province, 'year': year, 'daily_average': daily_average
                })
            except Exception as e:
                self.logger.error(f"爬取年份 {year} 失败: {e}")
                results.append({
                    'keyword': keyword, 'city': city_name, 'city_code': city_code,
                    'province': province, 'year': year, 'daily_average': None, 'error': str(e)
                })
            time.sleep(self.request_delay)
        return results
    
    def fetch_batch(self, keywords: List[str], cities: List[str], years: List[int], 
                    use_multi_keyword: bool = True) -> List[Dict[str, Any]]:
        """批量爬取（关键词×城市×年份的笛卡尔积）
        
        优化策略：
        - 使用多关键词并列爬取（最多5个关键词同时对比）
        - 对于同一个城市和关键词组，在同一页面上连续切换年份
        - 减少页面加载次数，提高效率
        
        Args:
            keywords: 关键词列表
            cities: 城市名称列表
            years: 年份列表
            use_multi_keyword: 是否使用多关键词并列爬取（默认True，更高效）
            
        Returns:
            爬取结果列表
        """
        results = []
        total_tasks = len(keywords) * len(cities) * len(years)
        self.logger.info(f"开始批量爬取: {len(keywords)}关键词 × {len(cities)}城市 × {len(years)}年份 = {total_tasks}任务")
        
        if use_multi_keyword and len(keywords) > 1:
            # 使用多关键词并列爬取（更高效）
            # 将关键词分组，每组最多5个
            keyword_groups = [keywords[i:i+5] for i in range(0, len(keywords), 5)]
            self.logger.info(f"使用多关键词并列爬取模式，分为 {len(keyword_groups)} 组")
            
            task_count = 0
            for city_name in cities:
                try:
                    if city_name == "全国":
                        city_code = "0"
                        province = ""
                    else:
                        city_code = self.city_code_manager.get_city_code(city_name)
                        city_info = self.city_code_manager.get_city_by_code(city_code)
                        province = city_info.get('province', '') if city_info else ''
                except CityCodeError as e:
                    self.logger.error(f"城市编码错误: {city_name}, {e}")
                    # 为该城市的所有关键词和年份添加错误结果
                    for keyword in keywords:
                        for year in years:
                            task_count += 1
                            results.append({
                                'keyword': keyword, 'city': city_name, 'city_code': '', 
                                'province': '', 'year': year, 'daily_average': None, 
                                'error': str(e)
                            })
                    continue
                
                # 多关键词模式：每个年份都重新加载页面
                # 注意：百度指数的URL参数不生效，必须通过UI选择地区和设置日期
                for kw_group in keyword_groups:
                    for year in years:
                        try:
                            # 每次都重新加载页面，通过UI设置地区和日期
                            self.logger.info(f"多关键词爬取: {kw_group}, {city_name}, {year}")
                            kw_results = self.fetch_multiple_keywords_annual_average(
                                kw_group, city_code, year,
                                city_name=city_name,
                                province_name=province
                            )
                            
                            # 将结果添加到列表
                            for kw in kw_group:
                                task_count += 1
                                daily_avg = kw_results.get(kw, 0.0)
                                results.append({
                                    'keyword': kw,
                                    'city': city_name,
                                    'city_code': city_code,
                                    'province': province,
                                    'year': year,
                                    'daily_average': daily_avg
                                })
                                self.logger.info(f"任务 {task_count}/{total_tasks}: {kw}, {city_name}, {year} = {daily_avg}")
                                
                        except Exception as e:
                            self.logger.error(f"多关键词爬取失败: {kw_group}, {city_name}, {year}, {e}")
                            # 为该组的所有关键词添加错误结果
                            for kw in kw_group:
                                task_count += 1
                                results.append({
                                    'keyword': kw, 'city': city_name, 'city_code': city_code,
                                    'province': province, 'year': year, 'daily_average': None,
                                    'error': str(e)
                                })
                        
                        time.sleep(self.request_delay)
        else:
            # 单关键词模式：逐个关键词爬取
            task_count = 0
            for city_name in cities:
                try:
                    if city_name == "全国":
                        city_code = "0"
                        province = ""
                    else:
                        city_code = self.city_code_manager.get_city_code(city_name)
                        city_info = self.city_code_manager.get_city_by_code(city_code)
                        province = city_info.get('province', '') if city_info else ''
                except CityCodeError as e:
                    self.logger.error(f"城市编码错误: {city_name}, {e}")
                    for keyword in keywords:
                        for year in years:
                            task_count += 1
                            results.append({
                                'keyword': keyword, 'city': city_name, 'city_code': '', 
                                'province': '', 'year': year, 'daily_average': None, 
                                'error': str(e)
                            })
                    continue
                
                for keyword in keywords:
                    # 对于同一个关键词，在同一页面上连续切换年份
                    first_year = True
                    for year in years:
                        task_count += 1
                        try:
                            if first_year:
                                # 第一个年份：完整加载页面
                                self.logger.info(f"任务 {task_count}/{total_tasks}: {keyword}, {city_name}, {year}")
                                daily_avg = self.fetch_annual_average(keyword, city_code, year)
                                first_year = False
                            else:
                                # 后续年份：只切换日期，不重新加载页面
                                self.logger.info(f"任务 {task_count}/{total_tasks} (切换年份): {keyword}, {city_name}, {year}")
                                daily_avg = self._switch_year_and_extract_single(keyword, year)
                            
                            results.append({
                                'keyword': keyword,
                                'city': city_name,
                                'city_code': city_code,
                                'province': province,
                                'year': year,
                                'daily_average': daily_avg
                            })
                            self.logger.info(f"结果: {keyword}, {city_name}, {year} = {daily_avg}")
                                
                        except Exception as e:
                            self.logger.error(f"任务 {task_count}/{total_tasks} 失败: {e}")
                            results.append({
                                'keyword': keyword, 'city': city_name, 'city_code': city_code,
                                'province': province, 'year': year, 'daily_average': None,
                                'error': str(e)
                            })
                            # 如果出错，下一个年份需要重新加载页面
                            first_year = True
                        
                        time.sleep(self.request_delay)
        
        self.logger.info(f"批量爬取完成: {total_tasks}个任务")
        return results
    
    def validate_credentials(self) -> bool:
        """验证凭证是否有效"""
        try:
            self._setup_cookies()
            page = self._page
            page.get('https://index.baidu.com/v2/main/index.html')
            time.sleep(3)
            return self._check_login_status(page)
        except Exception as e:
            self.logger.error(f"凭证验证失败: {e}")
            return False
    
    def get_city_info(self, city_name: str) -> Optional[Dict[str, str]]:
        """获取城市信息"""
        try:
            city_code = self.city_code_manager.get_city_code(city_name)
            return self.city_code_manager.get_city_by_code(city_code)
        except CityCodeError:
            return None
    
    def search_cities(self, keyword: str) -> List[Dict[str, str]]:
        """搜索城市"""
        return self.city_code_manager.search_city(keyword)
    
    def get_all_provinces(self) -> List[str]:
        """获取所有省份列表"""
        return self.city_code_manager.get_all_provinces()
    
    def get_cities_by_province(self, province_name: str) -> List[Dict[str, str]]:
        """获取指定省份的所有城市"""
        return self.city_code_manager.get_cities_by_province(province_name)
    
    def fetch_all_cities(
        self,
        keywords: List[str],
        years: List[int],
        provinces: List[str] = None,
        include_nationwide: bool = True,
        save_interval: int = 10,
        output_file: str = None,
        data_store = None,
        on_progress: callable = None
    ) -> List[Dict[str, Any]]:
        """爬取所有城市（或指定省份）的多年搜索均值，支持间断保存
        
        这是一个便捷方法，用于大规模爬取任务。支持：
        - 爬取所有362个城市或指定省份的城市
        - 每隔N个城市自动保存数据（防止中断丢失）
        - 进度回调函数
        - 自动跳过已爬取的数据（断点续爬）
        
        Args:
            keywords: 关键词列表
            years: 年份列表
            provinces: 省份列表，None表示所有省份
            include_nationwide: 是否包含全国数据
            save_interval: 每爬取多少个城市保存一次数据（默认10）
            output_file: 输出文件路径（不含扩展名），None则自动生成
            data_store: DataStore实例，None则自动创建
            on_progress: 进度回调函数，签名: (completed, total, current_city, current_result)
            
        Returns:
            所有爬取结果列表
            
        Example:
            >>> with BrowserScraper() as scraper:
            ...     results = scraper.fetch_all_cities(
            ...         keywords=["旅游", "美食"],
            ...         years=[2023, 2024],
            ...         provinces=["广东", "浙江"],  # 或 None 表示所有省份
            ...         save_interval=5
            ...     )
        """
        from src.data_store import DataStore
        from datetime import datetime
        
        # 初始化数据存储
        if data_store is None:
            data_store = DataStore()
        
        # 生成输出文件名
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            kw_str = "_".join(keywords[:3])  # 最多取3个关键词
            output_file = f"all_cities_{kw_str}_{timestamp}"
        
        # 获取城市列表
        cities = []
        if include_nationwide:
            cities.append({'city': '全国', 'province': '', 'code': '0'})
        
        if provinces:
            # 只爬取指定省份
            for province in provinces:
                try:
                    province_cities = self.city_code_manager.get_cities_by_province(province)
                    cities.extend(province_cities)
                except Exception as e:
                    self.logger.warning(f"获取省份 {province} 的城市失败: {e}")
        else:
            # 爬取所有城市
            all_cities = self.city_code_manager.get_all_cities()
            cities.extend(all_cities)
        
        total_cities = len(cities)
        total_tasks = len(keywords) * total_cities * len(years)
        
        self.logger.info(f"开始爬取所有城市: {len(keywords)}关键词 × {total_cities}城市 × {len(years)}年份 = {total_tasks}任务")
        self.logger.info(f"数据将每 {save_interval} 个城市保存一次")
        
        all_results = []
        completed_count = 0
        cities_since_save = 0
        
        # 将关键词分组（每组最多5个）
        keyword_groups = [keywords[i:i+5] for i in range(0, len(keywords), 5)]
        
        for city_idx, city_info in enumerate(cities):
            city_name = city_info.get('city', city_info.get('name', ''))
            city_code = city_info.get('code', '')
            province = city_info.get('province', '')
            
            if not city_name:
                continue
            
            # 处理全国的特殊情况
            if city_name == '全国':
                city_code = '0'
                province = ''
            elif not city_code:
                try:
                    city_code = self.city_code_manager.get_city_code(city_name)
                except:
                    self.logger.warning(f"无法获取城市编码: {city_name}")
                    continue
            
            self.logger.info(f"正在爬取城市 [{city_idx + 1}/{total_cities}]: {city_name} ({province})")
            
            city_results = []
            
            for year in years:
                for kw_group in keyword_groups:
                    try:
                        # 使用多关键词并列爬取
                        if len(kw_group) > 1:
                            kw_results = self.fetch_multiple_keywords_annual_average(
                                kw_group, city_code, year
                            )
                            for kw in kw_group:
                                result = {
                                    'keyword': kw,
                                    'city': city_name,
                                    'city_code': city_code,
                                    'province': province,
                                    'year': year,
                                    'daily_average': kw_results.get(kw, 0.0)
                                }
                                city_results.append(result)
                                completed_count += 1
                        else:
                            # 单个关键词
                            kw = kw_group[0]
                            daily_avg = self.fetch_annual_average(kw, city_code, year)
                            result = {
                                'keyword': kw,
                                'city': city_name,
                                'city_code': city_code,
                                'province': province,
                                'year': year,
                                'daily_average': daily_avg
                            }
                            city_results.append(result)
                            completed_count += 1
                        
                    except AuthenticationError:
                        self.logger.error("认证失败，停止爬取")
                        raise
                    except Exception as e:
                        self.logger.error(f"爬取失败: {city_name}, {year}, {kw_group}, {e}")
                        for kw in kw_group:
                            result = {
                                'keyword': kw,
                                'city': city_name,
                                'city_code': city_code,
                                'province': province,
                                'year': year,
                                'daily_average': None,
                                'error': str(e)
                            }
                            city_results.append(result)
                            completed_count += 1
                    
                    time.sleep(self.request_delay)
            
            # 保存该城市的结果
            for result in city_results:
                all_results.append(result)
                data_store.save_result(
                    keyword=result['keyword'],
                    city=result['city'],
                    year=result['year'],
                    daily_average=result.get('daily_average') or 0,
                    metadata={
                        'province': result.get('province', ''),
                        'city_code': result.get('city_code', ''),
                        'status': 'success' if result.get('daily_average') is not None else 'failed',
                        'error': result.get('error', '')
                    }
                )
            
            cities_since_save += 1
            
            # 进度回调
            if on_progress:
                try:
                    on_progress(completed_count, total_tasks, city_name, city_results)
                except:
                    pass
            
            # 间断保存
            if cities_since_save >= save_interval:
                self.logger.info(f"已完成 {city_idx + 1}/{total_cities} 个城市，保存数据...")
                try:
                    csv_path = data_store.export_to_csv(f"{output_file}.csv")
                    self.logger.info(f"数据已保存到: {csv_path}")
                except Exception as e:
                    self.logger.warning(f"保存数据失败: {e}")
                cities_since_save = 0
            
            # 显示进度
            progress_pct = (city_idx + 1) / total_cities * 100
            self.logger.info(f"进度: {progress_pct:.1f}% ({completed_count}/{total_tasks}任务)")
        
        # 最终保存
        self.logger.info("爬取完成，保存最终数据...")
        try:
            csv_path = data_store.export_to_csv(f"{output_file}.csv")
            json_path = data_store.export_to_json(f"{output_file}.json")
            self.logger.info(f"数据已保存到: {csv_path}, {json_path}")
        except Exception as e:
            self.logger.error(f"保存最终数据失败: {e}")
        
        # 统计结果
        success_count = sum(1 for r in all_results if r.get('daily_average') is not None)
        fail_count = len(all_results) - success_count
        self.logger.info(f"爬取完成: 总计 {len(all_results)} 条, 成功 {success_count} 条, 失败 {fail_count} 条")
        
        return all_results
    
    def fetch_province_cities(
        self,
        keywords: List[str],
        province: str,
        years: List[int],
        save_interval: int = 5,
        output_file: str = None
    ) -> List[Dict[str, Any]]:
        """爬取指定省份所有城市的数据（便捷方法）
        
        Args:
            keywords: 关键词列表
            province: 省份名称
            years: 年份列表
            save_interval: 保存间隔
            output_file: 输出文件名
            
        Returns:
            爬取结果列表
        """
        return self.fetch_all_cities(
            keywords=keywords,
            years=years,
            provinces=[province],
            include_nationwide=False,
            save_interval=save_interval,
            output_file=output_file
        )
    
    def close(self) -> None:
        """关闭浏览器"""
        if self._page:
            try:
                self._page.quit()
            except:
                pass
            self._page = None
            self._cookies_loaded = False
            self.logger.info("浏览器已关闭")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
