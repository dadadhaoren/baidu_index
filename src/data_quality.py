"""数据质量保证模块

该模块负责数据质量检查和报告生成，包括：
- 数值合理性验证（非负数）
- 年份范围验证
- "暂无数据"检测
- 质量报告生成
- 警告机制

需求：9.1, 9.2, 9.3, 9.4, 9.5
"""

import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


# 百度指数上线时间（2006年）
BAIDU_INDEX_START_YEAR = 2006


class QualityIssueType(Enum):
    """数据质量问题类型"""
    NEGATIVE_VALUE = "negative_value"           # 负数值
    INVALID_YEAR = "invalid_year"               # 无效年份
    NO_DATA = "no_data"                         # 暂无数据
    MISSING_VALUE = "missing_value"             # 缺失值
    ABNORMAL_VALUE = "abnormal_value"           # 异常值


class QualitySeverity(Enum):
    """问题严重程度"""
    WARNING = "warning"     # 警告
    ERROR = "error"         # 错误
    INFO = "info"           # 信息


@dataclass
class QualityIssue:
    """数据质量问题记录"""
    issue_type: QualityIssueType
    severity: QualitySeverity
    message: str
    keyword: str = ""
    city: str = ""
    year: int = 0
    value: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'issue_type': self.issue_type.value,
            'severity': self.severity.value,
            'message': self.message,
            'keyword': self.keyword,
            'city': self.city,
            'year': self.year,
            'value': self.value
        }


@dataclass
class QualityReport:
    """数据质量报告"""
    total_records: int
    valid_records: int
    invalid_records: int
    success_rate: float
    missing_count: int
    missing_rate: float
    abnormal_count: int
    abnormal_rate: float
    issues: List[QualityIssue] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    check_time: str = ""
    
    def __post_init__(self):
        if not self.check_time:
            self.check_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'total_records': self.total_records,
            'valid_records': self.valid_records,
            'invalid_records': self.invalid_records,
            'success_rate': self.success_rate,
            'missing_count': self.missing_count,
            'missing_rate': self.missing_rate,
            'abnormal_count': self.abnormal_count,
            'abnormal_rate': self.abnormal_rate,
            'issues': [issue.to_dict() for issue in self.issues],
            'warnings': self.warnings,
            'check_time': self.check_time
        }


class DataQualityChecker:
    """数据质量检查器
    
    负责验证爬取数据的质量，包括：
    - 数值合理性验证（非负数）
    - 年份范围验证
    - "暂无数据"检测
    
    需求：9.1, 9.2, 9.3
    """
    
    def __init__(self, quality_threshold: float = 80.0):
        """初始化数据质量检查器
        
        Args:
            quality_threshold: 质量阈值（百分比），低于此值将发出警告
        """
        self.logger = logging.getLogger(__name__)
        self.quality_threshold = quality_threshold
        self.issues: List[QualityIssue] = []
        self.logger.info(f"数据质量检查器初始化完成，质量阈值: {quality_threshold}%")
    
    def validate_value(self, value: float, keyword: str = "", 
                       city: str = "", year: int = 0) -> bool:
        """验证数值合理性（非负数）
        
        Args:
            value: 日均值
            keyword: 关键词（用于错误报告）
            city: 城市（用于错误报告）
            year: 年份（用于错误报告）
            
        Returns:
            True 表示有效，False 表示无效
            
        需求：9.1
        """
        if value is None:
            self.issues.append(QualityIssue(
                issue_type=QualityIssueType.MISSING_VALUE,
                severity=QualitySeverity.WARNING,
                message=f"数据缺失: keyword={keyword}, city={city}, year={year}",
                keyword=keyword,
                city=city,
                year=year,
                value=None
            ))
            return False
        
        if value < 0:
            self.issues.append(QualityIssue(
                issue_type=QualityIssueType.NEGATIVE_VALUE,
                severity=QualitySeverity.ERROR,
                message=f"日均值为负数: {value}",
                keyword=keyword,
                city=city,
                year=year,
                value=value
            ))
            self.logger.warning(f"数据质量问题: 日均值为负数 {value} (keyword={keyword}, city={city}, year={year})")
            return False
        
        return True
    
    def validate_year(self, year: int, keyword: str = "", 
                      city: str = "") -> bool:
        """验证年份范围合理性
        
        Args:
            year: 年份
            keyword: 关键词（用于错误报告）
            city: 城市（用于错误报告）
            
        Returns:
            True 表示有效，False 表示无效
            
        需求：9.3
        """
        current_year = datetime.now().year
        
        if year < BAIDU_INDEX_START_YEAR:
            self.issues.append(QualityIssue(
                issue_type=QualityIssueType.INVALID_YEAR,
                severity=QualitySeverity.ERROR,
                message=f"年份早于百度指数上线时间({BAIDU_INDEX_START_YEAR}): {year}",
                keyword=keyword,
                city=city,
                year=year
            ))
            self.logger.warning(f"数据质量问题: 年份 {year} 早于百度指数上线时间 (keyword={keyword}, city={city})")
            return False
        
        if year > current_year:
            self.issues.append(QualityIssue(
                issue_type=QualityIssueType.INVALID_YEAR,
                severity=QualitySeverity.ERROR,
                message=f"年份超过当前年份({current_year}): {year}",
                keyword=keyword,
                city=city,
                year=year
            ))
            self.logger.warning(f"数据质量问题: 年份 {year} 超过当前年份 (keyword={keyword}, city={city})")
            return False
        
        return True
    
    def check_no_data(self, value: float, keyword: str = "", 
                      city: str = "", year: int = 0) -> bool:
        """检测"暂无数据"情况
        
        当日均值为0.0时，可能表示该关键词在指定时间范围内无数据。
        
        Args:
            value: 日均值
            keyword: 关键词
            city: 城市
            year: 年份
            
        Returns:
            True 表示有数据，False 表示无数据
            
        需求：9.2
        """
        if value == 0.0:
            self.issues.append(QualityIssue(
                issue_type=QualityIssueType.NO_DATA,
                severity=QualitySeverity.INFO,
                message=f"暂无数据: keyword={keyword}, city={city}, year={year}",
                keyword=keyword,
                city=city,
                year=year,
                value=0.0
            ))
            self.logger.info(f"暂无数据: keyword={keyword}, city={city}, year={year}")
            return False
        
        return True
    
    def validate_record(self, record: Dict[str, Any]) -> bool:
        """验证单条记录的数据质量
        
        Args:
            record: 数据记录，包含keyword, city, year, daily_average等字段
            
        Returns:
            True 表示记录有效，False 表示记录存在问题
            
        需求：9.1, 9.2, 9.3
        """
        keyword = record.get('keyword', '')
        city = record.get('city', '')
        year = record.get('year', 0)
        daily_average = record.get('daily_average')
        
        is_valid = True
        
        # 验证年份
        if not self.validate_year(year, keyword, city):
            is_valid = False
        
        # 验证数值
        if not self.validate_value(daily_average, keyword, city, year):
            is_valid = False
        
        # 检测暂无数据（仅当值有效时）
        if daily_average is not None and daily_average >= 0:
            self.check_no_data(daily_average, keyword, city, year)
        
        return is_valid
    
    def validate_records(self, records: List[Dict[str, Any]]) -> List[bool]:
        """批量验证记录
        
        Args:
            records: 数据记录列表
            
        Returns:
            验证结果列表，True表示有效，False表示无效
        """
        return [self.validate_record(record) for record in records]
    
    def get_issues(self) -> List[QualityIssue]:
        """获取所有质量问题"""
        return self.issues.copy()
    
    def clear_issues(self) -> None:
        """清空质量问题记录"""
        self.issues = []
    
    def get_issue_count_by_type(self) -> Dict[str, int]:
        """按类型统计质量问题数量"""
        counts = {}
        for issue in self.issues:
            type_name = issue.issue_type.value
            counts[type_name] = counts.get(type_name, 0) + 1
        return counts


class QualityReportGenerator:
    """质量报告生成器
    
    负责生成数据质量报告，包括：
    - 统计成功率、异常率、缺失率
    - 生成质量报告
    - 实现警告机制
    
    需求：9.4, 9.5
    """
    
    def __init__(self, quality_threshold: float = 80.0):
        """初始化质量报告生成器
        
        Args:
            quality_threshold: 质量阈值（百分比），低于此值将发出警告
        """
        self.logger = logging.getLogger(__name__)
        self.quality_threshold = quality_threshold
        self.checker = DataQualityChecker(quality_threshold)
        self.logger.info(f"质量报告生成器初始化完成，质量阈值: {quality_threshold}%")
    
    def generate_report(self, records: List[Dict[str, Any]]) -> QualityReport:
        """生成数据质量报告
        
        Args:
            records: 数据记录列表
            
        Returns:
            质量报告对象
            
        需求：9.4
        """
        self.checker.clear_issues()
        
        total_records = len(records)
        
        if total_records == 0:
            return QualityReport(
                total_records=0,
                valid_records=0,
                invalid_records=0,
                success_rate=0.0,
                missing_count=0,
                missing_rate=0.0,
                abnormal_count=0,
                abnormal_rate=0.0,
                issues=[],
                warnings=["没有数据记录需要检查"]
            )
        
        # 验证所有记录
        validation_results = self.checker.validate_records(records)
        
        # 统计
        valid_records = sum(1 for r in validation_results if r)
        invalid_records = total_records - valid_records
        success_rate = (valid_records / total_records * 100) if total_records > 0 else 0.0
        
        # 统计缺失和异常
        issues = self.checker.get_issues()
        missing_count = sum(1 for i in issues if i.issue_type == QualityIssueType.MISSING_VALUE)
        no_data_count = sum(1 for i in issues if i.issue_type == QualityIssueType.NO_DATA)
        abnormal_count = sum(1 for i in issues if i.issue_type in [
            QualityIssueType.NEGATIVE_VALUE, 
            QualityIssueType.INVALID_YEAR
        ])
        
        # 计算比率
        missing_rate = (missing_count / total_records * 100) if total_records > 0 else 0.0
        abnormal_rate = (abnormal_count / total_records * 100) if total_records > 0 else 0.0
        
        # 生成警告
        warnings = self._generate_warnings(
            success_rate=success_rate,
            missing_rate=missing_rate,
            abnormal_rate=abnormal_rate,
            no_data_count=no_data_count,
            total_records=total_records
        )
        
        report = QualityReport(
            total_records=total_records,
            valid_records=valid_records,
            invalid_records=invalid_records,
            success_rate=round(success_rate, 2),
            missing_count=missing_count,
            missing_rate=round(missing_rate, 2),
            abnormal_count=abnormal_count,
            abnormal_rate=round(abnormal_rate, 2),
            issues=issues,
            warnings=warnings
        )
        
        self.logger.info(
            f"质量报告生成完成: 总记录={total_records}, 有效={valid_records}, "
            f"成功率={success_rate:.2f}%, 缺失率={missing_rate:.2f}%, 异常率={abnormal_rate:.2f}%"
        )
        
        return report
    
    def _generate_warnings(self, success_rate: float, missing_rate: float,
                          abnormal_rate: float, no_data_count: int,
                          total_records: int) -> List[str]:
        """生成警告信息
        
        Args:
            success_rate: 成功率
            missing_rate: 缺失率
            abnormal_rate: 异常率
            no_data_count: 无数据记录数
            total_records: 总记录数
            
        Returns:
            警告信息列表
            
        需求：9.5
        """
        warnings = []
        
        # 检查成功率是否低于阈值
        if success_rate < self.quality_threshold:
            warnings.append(
                f"警告: 数据质量低于阈值！成功率 {success_rate:.2f}% < 阈值 {self.quality_threshold}%"
            )
            self.logger.warning(f"数据质量低于阈值: {success_rate:.2f}% < {self.quality_threshold}%")
        
        # 检查缺失率
        if missing_rate > 10.0:
            warnings.append(f"警告: 数据缺失率较高 ({missing_rate:.2f}%)")
            self.logger.warning(f"数据缺失率较高: {missing_rate:.2f}%")
        
        # 检查异常率
        if abnormal_rate > 5.0:
            warnings.append(f"警告: 数据异常率较高 ({abnormal_rate:.2f}%)")
            self.logger.warning(f"数据异常率较高: {abnormal_rate:.2f}%")
        
        # 检查无数据记录
        if no_data_count > 0:
            no_data_rate = (no_data_count / total_records * 100) if total_records > 0 else 0.0
            if no_data_rate > 20.0:
                warnings.append(
                    f"提示: 有 {no_data_count} 条记录显示'暂无数据' ({no_data_rate:.2f}%)"
                )
        
        return warnings
    
    def check_quality_threshold(self, records: List[Dict[str, Any]]) -> bool:
        """检查数据质量是否达到阈值
        
        Args:
            records: 数据记录列表
            
        Returns:
            True 表示达到阈值，False 表示低于阈值
            
        需求：9.5
        """
        report = self.generate_report(records)
        return report.success_rate >= self.quality_threshold
    
    def format_report(self, report: QualityReport) -> str:
        """格式化质量报告为可读字符串
        
        Args:
            report: 质量报告对象
            
        Returns:
            格式化的报告字符串
        """
        lines = [
            "=" * 50,
            "数据质量报告",
            "=" * 50,
            f"检查时间: {report.check_time}",
            "",
            "【统计信息】",
            f"  总记录数: {report.total_records}",
            f"  有效记录: {report.valid_records}",
            f"  无效记录: {report.invalid_records}",
            f"  成功率: {report.success_rate}%",
            "",
            "【缺失情况】",
            f"  缺失记录数: {report.missing_count}",
            f"  缺失率: {report.missing_rate}%",
            "",
            "【异常情况】",
            f"  异常记录数: {report.abnormal_count}",
            f"  异常率: {report.abnormal_rate}%",
        ]
        
        if report.warnings:
            lines.extend([
                "",
                "【警告信息】"
            ])
            for warning in report.warnings:
                lines.append(f"  ⚠ {warning}")
        
        if report.issues:
            lines.extend([
                "",
                f"【问题详情】(共 {len(report.issues)} 个问题)"
            ])
            # 只显示前10个问题
            for i, issue in enumerate(report.issues[:10]):
                lines.append(
                    f"  {i+1}. [{issue.severity.value.upper()}] {issue.message}"
                )
            if len(report.issues) > 10:
                lines.append(f"  ... 还有 {len(report.issues) - 10} 个问题未显示")
        
        lines.append("=" * 50)
        
        return "\n".join(lines)


def validate_daily_average(value: float) -> bool:
    """验证日均值是否有效（非负数）
    
    这是一个便捷函数，用于快速验证单个值。
    
    Args:
        value: 日均值
        
    Returns:
        True 表示有效（非负数），False 表示无效
        
    需求：9.1
    """
    if value is None:
        return False
    return value >= 0


def validate_year_range(year: int) -> bool:
    """验证年份是否在有效范围内
    
    这是一个便捷函数，用于快速验证年份。
    
    Args:
        year: 年份
        
    Returns:
        True 表示有效，False 表示无效
        
    需求：9.3
    """
    current_year = datetime.now().year
    return BAIDU_INDEX_START_YEAR <= year <= current_year


def is_no_data(value: float) -> bool:
    """检测是否为"暂无数据"
    
    当日均值为0.0时，可能表示该关键词在指定时间范围内无数据。
    
    Args:
        value: 日均值
        
    Returns:
        True 表示无数据，False 表示有数据
        
    需求：9.2
    """
    return value == 0.0
