"""数据质量模块测试

包含单元测试，验证数据质量检查和报告生成功能。

需求：9.1, 9.2, 9.3, 9.4, 9.5
"""

import pytest
from datetime import datetime
from src.data_quality import (
    DataQualityChecker,
    QualityReportGenerator,
    QualityIssue,
    QualityIssueType,
    QualitySeverity,
    QualityReport,
    validate_daily_average,
    validate_year_range,
    is_no_data,
    BAIDU_INDEX_START_YEAR
)


class TestDataQualityChecker:
    """DataQualityChecker的单元测试
    
    测试数值合理性验证、年份范围验证和"暂无数据"检测。
    需求：9.1, 9.2, 9.3
    """
    
    def test_validate_positive_value(self):
        """测试验证正数值
        
        需求：9.1
        """
        checker = DataQualityChecker()
        
        # 正数应该通过验证
        assert checker.validate_value(100.0) is True
        assert checker.validate_value(0.01) is True
        assert checker.validate_value(999999.99) is True
    
    def test_validate_zero_value(self):
        """测试验证零值
        
        需求：9.1
        """
        checker = DataQualityChecker()
        
        # 零值应该通过验证（非负数）
        assert checker.validate_value(0.0) is True
    
    def test_validate_negative_value(self):
        """测试验证负数值
        
        需求：9.1
        """
        checker = DataQualityChecker()
        
        # 负数应该不通过验证
        assert checker.validate_value(-1.0, keyword="测试", city="北京", year=2023) is False
        assert checker.validate_value(-0.01, keyword="测试", city="北京", year=2023) is False
        
        # 应该记录问题
        issues = checker.get_issues()
        assert len(issues) == 2
        assert issues[0].issue_type == QualityIssueType.NEGATIVE_VALUE
        assert issues[0].severity == QualitySeverity.ERROR
    
    def test_validate_none_value(self):
        """测试验证None值
        
        需求：9.1
        """
        checker = DataQualityChecker()
        
        # None值应该不通过验证
        assert checker.validate_value(None, keyword="测试", city="北京", year=2023) is False
        
        # 应该记录缺失问题
        issues = checker.get_issues()
        assert len(issues) == 1
        assert issues[0].issue_type == QualityIssueType.MISSING_VALUE
    
    def test_validate_valid_year(self):
        """测试验证有效年份
        
        需求：9.3
        """
        checker = DataQualityChecker()
        current_year = datetime.now().year
        
        # 有效年份应该通过验证
        assert checker.validate_year(2023) is True
        assert checker.validate_year(BAIDU_INDEX_START_YEAR) is True
        assert checker.validate_year(current_year) is True
    
    def test_validate_year_before_baidu_index(self):
        """测试验证早于百度指数上线时间的年份
        
        需求：9.3
        """
        checker = DataQualityChecker()
        
        # 早于2006年的年份应该不通过验证
        assert checker.validate_year(2005, keyword="测试", city="北京") is False
        assert checker.validate_year(2000, keyword="测试", city="北京") is False
        
        # 应该记录问题
        issues = checker.get_issues()
        assert len(issues) == 2
        assert all(i.issue_type == QualityIssueType.INVALID_YEAR for i in issues)
    
    def test_validate_future_year(self):
        """测试验证未来年份
        
        需求：9.3
        """
        checker = DataQualityChecker()
        current_year = datetime.now().year
        
        # 未来年份应该不通过验证
        assert checker.validate_year(current_year + 1, keyword="测试", city="北京") is False
        assert checker.validate_year(current_year + 10, keyword="测试", city="北京") is False
        
        # 应该记录问题
        issues = checker.get_issues()
        assert len(issues) == 2
        assert all(i.issue_type == QualityIssueType.INVALID_YEAR for i in issues)
    
    def test_check_no_data_with_zero(self):
        """测试检测零值（暂无数据）
        
        需求：9.2
        """
        checker = DataQualityChecker()
        
        # 零值应该被检测为"暂无数据"
        assert checker.check_no_data(0.0, keyword="测试", city="北京", year=2023) is False
        
        # 应该记录问题
        issues = checker.get_issues()
        assert len(issues) == 1
        assert issues[0].issue_type == QualityIssueType.NO_DATA
        assert issues[0].severity == QualitySeverity.INFO
    
    def test_check_no_data_with_positive(self):
        """测试检测正数值（有数据）
        
        需求：9.2
        """
        checker = DataQualityChecker()
        
        # 正数值应该表示有数据
        assert checker.check_no_data(100.0, keyword="测试", city="北京", year=2023) is True
        
        # 不应该记录问题
        issues = checker.get_issues()
        assert len(issues) == 0
    
    def test_validate_record_valid(self):
        """测试验证有效记录
        
        需求：9.1, 9.2, 9.3
        """
        checker = DataQualityChecker()
        
        record = {
            'keyword': '旅游',
            'city': '北京',
            'year': 2023,
            'daily_average': 12345.67
        }
        
        assert checker.validate_record(record) is True
    
    def test_validate_record_invalid_year(self):
        """测试验证无效年份的记录
        
        需求：9.3
        """
        checker = DataQualityChecker()
        
        record = {
            'keyword': '旅游',
            'city': '北京',
            'year': 2000,  # 早于百度指数上线时间
            'daily_average': 12345.67
        }
        
        assert checker.validate_record(record) is False
    
    def test_validate_record_negative_value(self):
        """测试验证负数值的记录
        
        需求：9.1
        """
        checker = DataQualityChecker()
        
        record = {
            'keyword': '旅游',
            'city': '北京',
            'year': 2023,
            'daily_average': -100.0
        }
        
        assert checker.validate_record(record) is False
    
    def test_validate_records_batch(self):
        """测试批量验证记录
        
        需求：9.1, 9.2, 9.3
        """
        checker = DataQualityChecker()
        
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2000, 'daily_average': 200.0},  # 无效年份
            {'keyword': '购物', 'city': '广州', 'year': 2022, 'daily_average': -50.0},  # 负数值
            {'keyword': '酒店', 'city': '深圳', 'year': 2021, 'daily_average': 0.0},    # 暂无数据
        ]
        
        results = checker.validate_records(records)
        
        assert results[0] is True   # 有效
        assert results[1] is False  # 无效年份
        assert results[2] is False  # 负数值
        assert results[3] is True   # 零值是有效的（只是表示暂无数据）
    
    def test_clear_issues(self):
        """测试清空问题记录"""
        checker = DataQualityChecker()
        
        # 添加一些问题
        checker.validate_value(-1.0, keyword="测试", city="北京", year=2023)
        assert len(checker.get_issues()) > 0
        
        # 清空问题
        checker.clear_issues()
        assert len(checker.get_issues()) == 0
    
    def test_get_issue_count_by_type(self):
        """测试按类型统计问题数量"""
        checker = DataQualityChecker()
        
        # 添加不同类型的问题
        checker.validate_value(-1.0, keyword="测试1", city="北京", year=2023)
        checker.validate_value(-2.0, keyword="测试2", city="北京", year=2023)
        checker.validate_year(2000, keyword="测试3", city="北京")
        checker.check_no_data(0.0, keyword="测试4", city="北京", year=2023)
        
        counts = checker.get_issue_count_by_type()
        
        assert counts.get('negative_value', 0) == 2
        assert counts.get('invalid_year', 0) == 1
        assert counts.get('no_data', 0) == 1


class TestQualityReportGenerator:
    """QualityReportGenerator的单元测试
    
    测试质量报告生成和警告机制。
    需求：9.4, 9.5
    """
    
    def test_generate_report_all_valid(self):
        """测试生成全部有效数据的报告
        
        需求：9.4
        """
        generator = QualityReportGenerator()
        
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2022, 'daily_average': 200.0},
            {'keyword': '购物', 'city': '广州', 'year': 2021, 'daily_average': 300.0},
        ]
        
        report = generator.generate_report(records)
        
        assert report.total_records == 3
        assert report.valid_records == 3
        assert report.invalid_records == 0
        assert report.success_rate == 100.0
        assert report.missing_count == 0
        assert report.abnormal_count == 0
    
    def test_generate_report_with_invalid_data(self):
        """测试生成包含无效数据的报告
        
        需求：9.4
        """
        generator = QualityReportGenerator()
        
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2000, 'daily_average': 200.0},  # 无效年份
            {'keyword': '购物', 'city': '广州', 'year': 2022, 'daily_average': -50.0},  # 负数值
        ]
        
        report = generator.generate_report(records)
        
        assert report.total_records == 3
        assert report.valid_records == 1
        assert report.invalid_records == 2
        assert report.success_rate < 100.0
        assert report.abnormal_count == 2
    
    def test_generate_report_with_missing_data(self):
        """测试生成包含缺失数据的报告
        
        需求：9.4
        """
        generator = QualityReportGenerator()
        
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2022, 'daily_average': None},  # 缺失
            {'keyword': '购物', 'city': '广州', 'year': 2021, 'daily_average': None},  # 缺失
        ]
        
        report = generator.generate_report(records)
        
        assert report.total_records == 3
        assert report.missing_count == 2
        assert report.missing_rate > 0
    
    def test_generate_report_empty_records(self):
        """测试生成空记录的报告
        
        需求：9.4
        """
        generator = QualityReportGenerator()
        
        report = generator.generate_report([])
        
        assert report.total_records == 0
        assert report.valid_records == 0
        assert report.success_rate == 0.0
        assert len(report.warnings) > 0
    
    def test_warning_below_threshold(self):
        """测试低于阈值时的警告
        
        需求：9.5
        """
        generator = QualityReportGenerator(quality_threshold=80.0)
        
        # 创建50%有效的数据
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2000, 'daily_average': 200.0},  # 无效
        ]
        
        report = generator.generate_report(records)
        
        # 应该有警告
        assert len(report.warnings) > 0
        assert any('低于阈值' in w for w in report.warnings)
    
    def test_warning_high_missing_rate(self):
        """测试高缺失率时的警告
        
        需求：9.5
        """
        generator = QualityReportGenerator()
        
        # 创建高缺失率的数据（>10%）
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2022, 'daily_average': None},
            {'keyword': '购物', 'city': '广州', 'year': 2021, 'daily_average': None},
        ]
        
        report = generator.generate_report(records)
        
        # 缺失率 > 10%，应该有警告
        assert report.missing_rate > 10.0
        assert any('缺失率' in w for w in report.warnings)
    
    def test_check_quality_threshold_pass(self):
        """测试质量阈值检查通过
        
        需求：9.5
        """
        generator = QualityReportGenerator(quality_threshold=80.0)
        
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2022, 'daily_average': 200.0},
            {'keyword': '购物', 'city': '广州', 'year': 2021, 'daily_average': 300.0},
        ]
        
        assert generator.check_quality_threshold(records) is True
    
    def test_check_quality_threshold_fail(self):
        """测试质量阈值检查失败
        
        需求：9.5
        """
        generator = QualityReportGenerator(quality_threshold=80.0)
        
        # 只有1/3有效，低于80%阈值
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2000, 'daily_average': 200.0},  # 无效
            {'keyword': '购物', 'city': '广州', 'year': 2022, 'daily_average': -50.0},  # 无效
        ]
        
        assert generator.check_quality_threshold(records) is False
    
    def test_format_report(self):
        """测试格式化报告
        
        需求：9.4
        """
        generator = QualityReportGenerator()
        
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
            {'keyword': '美食', 'city': '上海', 'year': 2000, 'daily_average': 200.0},
        ]
        
        report = generator.generate_report(records)
        formatted = generator.format_report(report)
        
        # 验证格式化输出包含关键信息
        assert '数据质量报告' in formatted
        assert '总记录数' in formatted
        assert '成功率' in formatted
    
    def test_report_to_dict(self):
        """测试报告转换为字典"""
        generator = QualityReportGenerator()
        
        records = [
            {'keyword': '旅游', 'city': '北京', 'year': 2023, 'daily_average': 100.0},
        ]
        
        report = generator.generate_report(records)
        report_dict = report.to_dict()
        
        assert 'total_records' in report_dict
        assert 'success_rate' in report_dict
        assert 'issues' in report_dict
        assert 'warnings' in report_dict


class TestConvenienceFunctions:
    """便捷函数的单元测试"""
    
    def test_validate_daily_average_positive(self):
        """测试验证正数日均值"""
        assert validate_daily_average(100.0) is True
        assert validate_daily_average(0.0) is True
        assert validate_daily_average(0.01) is True
    
    def test_validate_daily_average_negative(self):
        """测试验证负数日均值"""
        assert validate_daily_average(-1.0) is False
        assert validate_daily_average(-0.01) is False
    
    def test_validate_daily_average_none(self):
        """测试验证None日均值"""
        assert validate_daily_average(None) is False
    
    def test_validate_year_range_valid(self):
        """测试验证有效年份范围"""
        current_year = datetime.now().year
        
        assert validate_year_range(2023) is True
        assert validate_year_range(BAIDU_INDEX_START_YEAR) is True
        assert validate_year_range(current_year) is True
    
    def test_validate_year_range_invalid(self):
        """测试验证无效年份范围"""
        current_year = datetime.now().year
        
        assert validate_year_range(2005) is False
        assert validate_year_range(current_year + 1) is False
    
    def test_is_no_data_zero(self):
        """测试检测零值为无数据"""
        assert is_no_data(0.0) is True
    
    def test_is_no_data_positive(self):
        """测试检测正数值为有数据"""
        assert is_no_data(100.0) is False
        assert is_no_data(0.01) is False


class TestQualityIssue:
    """QualityIssue数据类的测试"""
    
    def test_issue_to_dict(self):
        """测试问题转换为字典"""
        issue = QualityIssue(
            issue_type=QualityIssueType.NEGATIVE_VALUE,
            severity=QualitySeverity.ERROR,
            message="测试消息",
            keyword="旅游",
            city="北京",
            year=2023,
            value=-100.0
        )
        
        issue_dict = issue.to_dict()
        
        assert issue_dict['issue_type'] == 'negative_value'
        assert issue_dict['severity'] == 'error'
        assert issue_dict['message'] == '测试消息'
        assert issue_dict['keyword'] == '旅游'
        assert issue_dict['city'] == '北京'
        assert issue_dict['year'] == 2023
        assert issue_dict['value'] == -100.0
