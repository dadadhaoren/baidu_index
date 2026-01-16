"""任务管理器测试模块

测试TaskManager类的功能，包括：
- 任务创建
- 任务执行
- 进度跟踪
- 报告生成

需求：6.1, 6.2, 6.3, 6.4, 6.5
"""

import pytest
from datetime import datetime, timedelta
from src.task_manager import TaskManager, Task, TaskStatus, TaskReport


class TestTaskCreation:
    """测试任务创建功能
    
    需求：6.1
    """
    
    def test_create_tasks_cartesian_product(self):
        """测试任务创建的笛卡尔积逻辑"""
        manager = TaskManager()
        
        keywords = ["旅游", "美食"]
        cities = [
            {"city": "广州", "code": "95", "province": "广东"},
            {"city": "深圳", "code": "94", "province": "广东"}
        ]
        years = [2022, 2023]
        
        tasks = manager.create_tasks(keywords, cities, years)
        
        # 验证任务数量 = 关键词数 × 城市数 × 年份数
        assert len(tasks) == 2 * 2 * 2  # 8个任务
        assert manager.get_task_count() == 8
    
    def test_create_tasks_single_combination(self):
        """测试单个组合的任务创建"""
        manager = TaskManager()
        
        keywords = ["旅游"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        tasks = manager.create_tasks(keywords, cities, years)
        
        assert len(tasks) == 1
        task = tasks[0]
        assert task.keyword == "旅游"
        assert task.city == "广州"
        assert task.city_code == "95"
        assert task.year == 2023
        assert task.province == "广东"
        assert task.status == TaskStatus.PENDING
    
    def test_create_tasks_empty_lists(self):
        """测试空列表的任务创建"""
        manager = TaskManager()
        
        # 空关键词列表
        tasks = manager.create_tasks([], [{"city": "广州", "code": "95"}], [2023])
        assert len(tasks) == 0
        
        # 空城市列表
        tasks = manager.create_tasks(["旅游"], [], [2023])
        assert len(tasks) == 0
        
        # 空年份列表
        tasks = manager.create_tasks(["旅游"], [{"city": "广州", "code": "95"}], [])
        assert len(tasks) == 0
    
    def test_task_initial_status(self):
        """测试任务初始状态"""
        manager = TaskManager()
        
        keywords = ["旅游"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        tasks = manager.create_tasks(keywords, cities, years)
        
        for task in tasks:
            assert task.status == TaskStatus.PENDING
            assert task.result is None
            assert task.error is None


class TestTaskExecution:
    """测试任务执行功能
    
    需求：6.2, 6.3
    """
    
    def test_execute_tasks_without_scraper(self):
        """测试没有scraper时的任务执行"""
        manager = TaskManager()
        
        keywords = ["旅游"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        tasks = manager.create_tasks(keywords, cities, years)
        report = manager.execute_tasks(delay=0)
        
        # 验证任务状态
        assert tasks[0].status == TaskStatus.COMPLETED
        
        # 验证报告
        assert report.total_tasks == 1
        assert report.completed == 1
        assert report.failed == 0
        assert report.success_rate == 100.0
    
    def test_execute_multiple_tasks(self):
        """测试执行多个任务"""
        manager = TaskManager()
        
        keywords = ["旅游", "美食"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2022, 2023]
        
        tasks = manager.create_tasks(keywords, cities, years)
        report = manager.execute_tasks(delay=0)
        
        # 验证所有任务都完成
        assert report.total_tasks == 4
        assert report.completed == 4
        assert report.failed == 0
        assert report.success_rate == 100.0
    
    def test_task_failure_isolation(self):
        """测试任务失败隔离性
        
        验证单个任务失败不影响其他任务
        需求：6.3
        """
        # 创建一个会失败的mock scraper
        class FailingScraper:
            def __init__(self):
                self.call_count = 0
            
            def fetch_annual_average(self, keyword, city_code, year):
                self.call_count += 1
                if self.call_count == 2:  # 第二个任务失败
                    raise Exception("模拟失败")
                return 1000.0
        
        scraper = FailingScraper()
        manager = TaskManager(scraper=scraper)
        
        keywords = ["旅游", "美食", "购物"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        tasks = manager.create_tasks(keywords, cities, years)
        report = manager.execute_tasks(delay=0)
        
        # 验证：1个失败，2个成功
        assert report.total_tasks == 3
        assert report.completed == 2
        assert report.failed == 1
        
        # 验证失败的任务
        assert len(report.failed_tasks) == 1
        assert report.failed_tasks[0].keyword == "美食"
        assert report.failed_tasks[0].error == "模拟失败"
        
        # 验证成功的任务
        successful_tasks = [t for t in tasks if t.status == TaskStatus.COMPLETED]
        assert len(successful_tasks) == 2
    
    def test_execute_empty_task_list(self):
        """测试执行空任务列表"""
        manager = TaskManager()
        
        report = manager.execute_tasks(delay=0)
        
        assert report.total_tasks == 0
        assert report.completed == 0
        assert report.failed == 0
        assert report.success_rate == 0.0


class TestProgressTracking:
    """测试进度跟踪功能
    
    需求：6.4
    """
    
    def test_get_progress_initial(self):
        """测试初始进度"""
        manager = TaskManager()
        
        keywords = ["旅游"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        manager.create_tasks(keywords, cities, years)
        progress = manager.get_progress()
        
        assert progress['total'] == 1
        assert progress['completed'] == 0
        assert progress['failed'] == 0
        assert progress['pending'] == 1
        assert progress['running'] == 0
        assert progress['progress_percentage'] == 0.0
    
    def test_get_progress_after_execution(self):
        """测试执行后的进度"""
        manager = TaskManager()
        
        keywords = ["旅游", "美食"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        manager.create_tasks(keywords, cities, years)
        manager.execute_tasks(delay=0)
        progress = manager.get_progress()
        
        assert progress['total'] == 2
        assert progress['completed'] == 2
        assert progress['failed'] == 0
        assert progress['pending'] == 0
        assert progress['progress_percentage'] == 100.0
    
    def test_get_progress_with_failures(self):
        """测试有失败任务时的进度"""
        class FailingScraper:
            def fetch_annual_average(self, keyword, city_code, year):
                if keyword == "美食":
                    raise Exception("失败")
                return 1000.0
        
        scraper = FailingScraper()
        manager = TaskManager(scraper=scraper)
        
        keywords = ["旅游", "美食"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        manager.create_tasks(keywords, cities, years)
        manager.execute_tasks(delay=0)
        progress = manager.get_progress()
        
        assert progress['total'] == 2
        assert progress['completed'] == 1
        assert progress['failed'] == 1
        assert progress['progress_percentage'] == 100.0  # 完成+失败=100%
    
    def test_get_progress_empty_tasks(self):
        """测试空任务列表的进度"""
        manager = TaskManager()
        progress = manager.get_progress()
        
        assert progress['total'] == 0
        assert progress['completed'] == 0
        assert progress['failed'] == 0
        assert progress['pending'] == 0
        assert progress['running'] == 0
        assert progress['progress_percentage'] == 0.0
        assert progress['current_task'] is None


class TestReportGeneration:
    """测试报告生成功能
    
    需求：6.5
    """
    
    def test_generate_report_all_success(self):
        """测试全部成功的报告"""
        manager = TaskManager()
        
        keywords = ["旅游", "美食"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        manager.create_tasks(keywords, cities, years)
        report = manager.execute_tasks(delay=0)
        
        assert report.total_tasks == 2
        assert report.completed == 2
        assert report.failed == 0
        assert report.success_rate == 100.0
        assert len(report.failed_tasks) == 0
        assert isinstance(report.start_time, datetime)
        assert isinstance(report.end_time, datetime)
        assert isinstance(report.duration, timedelta)
    
    def test_generate_report_with_failures(self):
        """测试有失败任务的报告"""
        class FailingScraper:
            def fetch_annual_average(self, keyword, city_code, year):
                if keyword == "美食":
                    raise Exception("失败")
                return 1000.0
        
        scraper = FailingScraper()
        manager = TaskManager(scraper=scraper)
        
        keywords = ["旅游", "美食", "购物"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        manager.create_tasks(keywords, cities, years)
        report = manager.execute_tasks(delay=0)
        
        assert report.total_tasks == 3
        assert report.completed == 2
        assert report.failed == 1
        assert report.success_rate == 66.67
        assert len(report.failed_tasks) == 1
        assert report.failed_tasks[0].keyword == "美食"
    
    def test_report_to_dict(self):
        """测试报告转换为字典"""
        manager = TaskManager()
        
        keywords = ["旅游"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        manager.create_tasks(keywords, cities, years)
        report = manager.execute_tasks(delay=0)
        report_dict = report.to_dict()
        
        assert 'total_tasks' in report_dict
        assert 'completed' in report_dict
        assert 'failed' in report_dict
        assert 'success_rate' in report_dict
        assert 'start_time' in report_dict
        assert 'end_time' in report_dict
        assert 'duration' in report_dict
        assert 'failed_tasks' in report_dict


class TestTaskDataClass:
    """测试Task数据类
    
    需求：6.1
    """
    
    def test_task_creation(self):
        """测试任务创建"""
        task = Task(
            keyword="旅游",
            city="广州",
            city_code="95",
            year=2023,
            province="广东"
        )
        
        assert task.keyword == "旅游"
        assert task.city == "广州"
        assert task.city_code == "95"
        assert task.year == 2023
        assert task.province == "广东"
        assert task.status == TaskStatus.PENDING
        assert task.result is None
        assert task.error is None
    
    def test_task_status_conversion(self):
        """测试任务状态转换"""
        task = Task(
            keyword="旅游",
            city="广州",
            city_code="95",
            year=2023,
            status="completed"
        )
        
        assert task.status == TaskStatus.COMPLETED
    
    def test_task_to_dict(self):
        """测试任务转换为字典"""
        task = Task(
            keyword="旅游",
            city="广州",
            city_code="95",
            year=2023,
            province="广东",
            result=1234.56,
            error=None
        )
        
        task_dict = task.to_dict()
        
        assert task_dict['keyword'] == "旅游"
        assert task_dict['city'] == "广州"
        assert task_dict['city_code'] == "95"
        assert task_dict['year'] == 2023
        assert task_dict['province'] == "广东"
        assert task_dict['result'] == 1234.56
        assert task_dict['status'] == 'pending'


class TestPropertyBatchTaskCompleteness:
    """属性测试：批量任务完整性
    
    验证任务数量等于关键词×城市×年份
    需求：6.1
    属性 3：批量任务完整性
    """
    
    def test_property_batch_task_completeness(self):
        """属性测试：批量任务完整性
        
        **属性 3：批量任务完整性**
        **验证：需求 6.1**
        
        对于任意关键词列表K、城市列表C和年份列表Y，
        生成的任务数量应等于 |K| × |C| × |Y|
        
        Feature: baidu-index-scraper, Property 3: 批量任务完整性
        """
        from hypothesis import given, strategies as st, settings, assume
        
        # 定义策略：生成关键词、城市和年份列表
        # 使用简单的文本策略，避免字符集冲突
        keywords_strategy = st.lists(
            st.text(min_size=1, max_size=10, alphabet='abcdefghijklmnopqrstuvwxyz0123456789'),
            min_size=0,
            max_size=10,
            unique=True
        )
        
        # 生成城市列表，确保城市编码唯一
        # 使用unique_by参数确保code字段唯一
        cities_strategy = st.lists(
            st.builds(
                dict,
                city=st.text(min_size=1, max_size=10, alphabet='abcdefghijklmnopqrstuvwxyz'),
                code=st.text(min_size=1, max_size=5, alphabet='0123456789'),
                province=st.text(min_size=1, max_size=10, alphabet='abcdefghijklmnopqrstuvwxyz')
            ),
            min_size=0,
            max_size=10,
            unique_by=lambda x: x['code']  # 确保城市编码唯一
        )
        
        years_strategy = st.lists(
            st.integers(min_value=2010, max_value=2025),
            min_size=0,
            max_size=10,
            unique=True
        )
        
        @given(
            keywords=keywords_strategy,
            cities=cities_strategy,
            years=years_strategy
        )
        @settings(max_examples=100)
        def property_test(keywords, cities, years):
            """属性测试函数"""
            manager = TaskManager()
            tasks = manager.create_tasks(keywords, cities, years)
            
            # 验证：任务数量 = |K| × |C| × |Y|
            expected_count = len(keywords) * len(cities) * len(years)
            actual_count = len(tasks)
            
            assert actual_count == expected_count, (
                f"任务数量不匹配: 期望 {expected_count} "
                f"(关键词:{len(keywords)} × 城市:{len(cities)} × 年份:{len(years)}), "
                f"实际 {actual_count}"
            )
            
            # 额外验证：每个任务的组合应该是唯一的
            if expected_count > 0:
                task_combinations = set()
                for task in tasks:
                    combination = (task.keyword, task.city_code, task.year)
                    assert combination not in task_combinations, (
                        f"发现重复的任务组合: {combination}"
                    )
                    task_combinations.add(combination)
        
        # 运行属性测试（100次迭代）
        property_test()


class TestPropertyTaskFailureIsolation:
    """属性测试：任务失败隔离性
    
    验证单个任务失败不影响其他任务
    需求：6.3
    属性 4：任务失败隔离性
    """
    
    def test_property_task_failure_isolation(self):
        """属性测试：任务失败隔离性
        
        **属性 4：任务失败隔离性**
        **验证：需求 6.3**
        
        对于任意任务列表，如果某个任务失败，后续任务仍应被执行，
        且失败任务数加成功任务数应等于总任务数。
        
        Feature: baidu-index-scraper, Property 4: 任务失败隔离性
        """
        from hypothesis import given, strategies as st, settings, assume
        
        # 定义策略：生成任务数量和失败任务索引集合
        task_count_strategy = st.integers(min_value=1, max_value=20)
        
        @given(
            task_count=task_count_strategy,
            failure_indices=st.data()
        )
        @settings(max_examples=100)
        def property_test(task_count, failure_indices):
            """属性测试函数"""
            # 生成失败任务的索引集合（0到task_count-1之间的随机子集）
            max_failures = min(task_count, 10)  # 限制最多10个失败
            failure_set = failure_indices.draw(
                st.sets(
                    st.integers(min_value=0, max_value=task_count - 1),
                    min_size=0,
                    max_size=max_failures
                )
            )
            
            # 创建一个会在特定索引失败的mock scraper
            class SelectiveFailingScraper:
                def __init__(self, failure_indices_set):
                    self.failure_indices = failure_indices_set
                    self.call_count = 0
                
                def fetch_annual_average(self, keyword, city_code, year):
                    current_index = self.call_count
                    self.call_count += 1
                    
                    if current_index in self.failure_indices:
                        raise Exception(f"模拟失败 at index {current_index}")
                    return 1000.0 + current_index  # 返回不同的值以便验证
            
            scraper = SelectiveFailingScraper(failure_set)
            manager = TaskManager(scraper=scraper)
            
            # 创建任务列表
            keywords = [f"keyword_{i}" for i in range(task_count)]
            cities = [{"city": "TestCity", "code": "99", "province": "TestProvince"}]
            years = [2023]
            
            tasks = manager.create_tasks(keywords, cities, years)
            report = manager.execute_tasks(delay=0)
            
            # 验证：失败任务数 + 成功任务数 = 总任务数
            assert report.completed + report.failed == report.total_tasks, (
                f"任务总数不匹配: 完成 {report.completed} + 失败 {report.failed} "
                f"!= 总数 {report.total_tasks}"
            )
            
            # 验证：失败任务数应该等于预期的失败数
            expected_failures = len(failure_set)
            assert report.failed == expected_failures, (
                f"失败任务数不匹配: 期望 {expected_failures}, 实际 {report.failed}"
            )
            
            # 验证：成功任务数应该等于总数减去失败数
            expected_success = task_count - expected_failures
            assert report.completed == expected_success, (
                f"成功任务数不匹配: 期望 {expected_success}, 实际 {report.completed}"
            )
            
            # 验证：所有任务都应该被处理（状态不是PENDING）
            pending_tasks = [t for t in tasks if t.status == TaskStatus.PENDING]
            assert len(pending_tasks) == 0, (
                f"发现 {len(pending_tasks)} 个未处理的任务"
            )
            
            # 验证：失败的任务应该有错误信息
            failed_tasks = [t for t in tasks if t.status == TaskStatus.FAILED]
            for task in failed_tasks:
                assert task.error is not None, (
                    f"失败任务 {task.keyword} 没有错误信息"
                )
                assert "模拟失败" in task.error, (
                    f"失败任务 {task.keyword} 的错误信息不正确: {task.error}"
                )
            
            # 验证：成功的任务应该有结果
            successful_tasks = [t for t in tasks if t.status == TaskStatus.COMPLETED]
            for task in successful_tasks:
                assert task.result is not None, (
                    f"成功任务 {task.keyword} 没有结果"
                )
                assert task.error is None, (
                    f"成功任务 {task.keyword} 不应该有错误信息"
                )
        
        # 运行属性测试（100次迭代）
        property_test()


class TestIntegration:
    """集成测试
    
    测试TaskManager与其他组件的集成
    """
    
    def test_integration_with_scraper_and_datastore(self):
        """测试与scraper和datastore的集成"""
        # Mock scraper
        class MockScraper:
            def fetch_annual_average(self, keyword, city_code, year):
                return 1234.56
        
        # Mock data store
        class MockDataStore:
            def __init__(self):
                self.saved_data = []
            
            def save_result(self, keyword, city, year, daily_average, metadata=None):
                self.saved_data.append({
                    'keyword': keyword,
                    'city': city,
                    'year': year,
                    'daily_average': daily_average,
                    'metadata': metadata
                })
        
        scraper = MockScraper()
        data_store = MockDataStore()
        manager = TaskManager(scraper=scraper, data_store=data_store)
        
        keywords = ["旅游"]
        cities = [{"city": "广州", "code": "95", "province": "广东"}]
        years = [2023]
        
        manager.create_tasks(keywords, cities, years)
        report = manager.execute_tasks(delay=0)
        
        # 验证任务执行成功
        assert report.completed == 1
        assert report.failed == 0
        
        # 验证数据已保存
        assert len(data_store.saved_data) == 1
        saved = data_store.saved_data[0]
        assert saved['keyword'] == "旅游"
        assert saved['city'] == "广州"
        assert saved['year'] == 2023
        assert saved['daily_average'] == 1234.56
