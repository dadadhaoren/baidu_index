"""任务管理器模块

该模块负责管理批量爬取任务的执行，包括：
- 任务创建（笛卡尔积）
- 任务队列执行
- 进度跟踪
- 任务报告生成

支持使用BrowserScraper（基于DrissionPage的浏览器爬虫）执行任务。

需求：6.1, 6.2, 6.3, 6.4, 6.5
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Union, TYPE_CHECKING
from datetime import datetime, timedelta
from enum import Enum

if TYPE_CHECKING:
    from src.browser_scraper import BrowserScraper
    from src.scraper import Scraper


class TaskStatus(Enum):
    """任务状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Task:
    """任务数据类
    
    表示单个爬取任务，包含关键词、城市、年份等信息。
    
    需求：6.1
    """
    keyword: str
    city: str
    city_code: str
    year: int
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[float] = None
    error: Optional[str] = None
    province: str = ""
    
    def __post_init__(self):
        """初始化后处理，确保status是TaskStatus枚举"""
        if isinstance(self.status, str):
            self.status = TaskStatus(self.status)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典
        
        Returns:
            任务信息字典
        """
        return {
            'keyword': self.keyword,
            'city': self.city,
            'city_code': self.city_code,
            'year': self.year,
            'status': self.status.value,
            'result': self.result,
            'error': self.error,
            'province': self.province
        }


@dataclass
class TaskReport:
    """任务报告数据类
    
    包含任务执行的统计信息。
    
    需求：6.5
    """
    total_tasks: int
    completed: int
    failed: int
    success_rate: float
    start_time: datetime
    end_time: datetime
    duration: timedelta
    failed_tasks: List[Task] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典
        
        Returns:
            报告信息字典
        """
        return {
            'total_tasks': self.total_tasks,
            'completed': self.completed,
            'failed': self.failed,
            'success_rate': self.success_rate,
            'start_time': self.start_time.strftime("%Y-%m-%d %H:%M:%S"),
            'end_time': self.end_time.strftime("%Y-%m-%d %H:%M:%S"),
            'duration': str(self.duration),
            'failed_tasks': [task.to_dict() for task in self.failed_tasks]
        }



class TaskManager:
    """任务管理器
    
    负责管理批量爬取任务的执行，包括任务创建、队列执行、
    进度跟踪和报告生成。
    
    支持BrowserScraper（推荐）和旧版Scraper。
    
    需求：6.1, 6.2, 6.3, 6.4, 6.5
    """
    
    def __init__(self, scraper: Union['BrowserScraper', 'Scraper', None] = None, 
                 data_store=None, request_delay: float = 3.0):
        """初始化任务管理器
        
        Args:
            scraper: 爬虫引擎实例（BrowserScraper或Scraper，可选）
            data_store: 数据存储实例（可选）
            request_delay: 请求间隔时间（秒），默认3秒
            
        需求：6.1
        """
        self.logger = logging.getLogger(__name__)
        self.scraper = scraper
        self.data_store = data_store
        self.request_delay = request_delay
        self.tasks: List[Task] = []
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.current_task_index: int = 0
        self._stop_requested: bool = False
        self.logger.info("任务管理器初始化完成")
    
    def create_tasks(self, keywords: List[str], cities: List[Dict[str, str]],
                    years: List[int]) -> List[Task]:
        """创建任务列表（关键词×城市×年份的笛卡尔积）
        
        Args:
            keywords: 关键词列表
            cities: 城市信息列表，每个元素包含city, city_code, province
            years: 年份列表
            
        Returns:
            任务列表
            
        需求：6.1
        """
        self.logger.info(
            f"开始创建任务: {len(keywords)} 个关键词 × "
            f"{len(cities)} 个城市 × {len(years)} 个年份"
        )
        
        tasks = []
        
        # 生成笛卡尔积
        for keyword in keywords:
            for city_info in cities:
                for year in years:
                    task = Task(
                        keyword=keyword,
                        city=city_info.get('city', ''),
                        city_code=city_info.get('code', city_info.get('city_code', '')),
                        year=year,
                        province=city_info.get('province', ''),
                        status=TaskStatus.PENDING
                    )
                    tasks.append(task)
        
        self.tasks = tasks
        self.logger.info(f"任务创建完成，共 {len(tasks)} 个任务")
        return tasks
    
    def execute_tasks(self, tasks: List[Task] = None, delay: float = None) -> 'TaskReport':
        """执行任务列表
        
        Args:
            tasks: 任务列表，如果为None则使用self.tasks
            delay: 任务间延迟时间（秒），如果为None则使用self.request_delay
            
        Returns:
            任务执行报告
            
        需求：6.2, 6.3
        """
        if tasks is not None:
            self.tasks = tasks
        
        if delay is None:
            delay = self.request_delay
        
        if not self.tasks:
            # 没有任务，返回空报告
            self.logger.warning("没有任务需要执行")
            return self._generate_empty_report()
        
        self.logger.info(f"开始执行任务，共 {len(self.tasks)} 个任务")
        self.start_time = datetime.now()
        self.current_task_index = 0
        self._stop_requested = False
        
        # 执行每个任务
        for i, task in enumerate(self.tasks):
            if self._stop_requested:
                self.logger.info("收到停止请求，终止任务执行")
                break
                
            self.current_task_index = i
            
            try:
                # 更新任务状态为运行中
                task.status = TaskStatus.RUNNING
                self.logger.debug(
                    f"执行任务 {i+1}/{len(self.tasks)}: "
                    f"keyword={task.keyword}, city={task.city}, year={task.year}"
                )
                
                # 执行任务（如果有scraper）
                if self.scraper:
                    result = self._execute_single_task(task)
                    task.result = result
                    task.status = TaskStatus.COMPLETED
                    self.logger.info(
                        f"任务 {i+1}/{len(self.tasks)} 完成: "
                        f"keyword={task.keyword}, city={task.city}, year={task.year}, result={result}"
                    )
                    
                    # 保存结果（如果有data_store）
                    if self.data_store and result is not None:
                        self.data_store.save_result(
                            keyword=task.keyword,
                            city=task.city,
                            year=task.year,
                            daily_average=result,
                            metadata={
                                'province': task.province,
                                'city_code': task.city_code,
                                'status': 'success'
                            }
                        )
                else:
                    # 没有scraper，标记为完成（用于测试）
                    task.status = TaskStatus.COMPLETED
                
            except Exception as e:
                # 任务失败，记录错误但继续执行其他任务
                task.status = TaskStatus.FAILED
                task.error = str(e)
                self.logger.error(
                    f"任务 {i+1}/{len(self.tasks)} 失败: "
                    f"keyword={task.keyword}, city={task.city}, year={task.year}, error={e}"
                )
            
            # 任务间延迟（除了最后一个任务）
            if i < len(self.tasks) - 1 and not self._stop_requested:
                time.sleep(delay)
        
        self.end_time = datetime.now()
        self.logger.info(f"任务执行完成，耗时: {self.end_time - self.start_time}")
        
        # 生成报告
        return self.generate_report()
    
    def stop(self) -> None:
        """请求停止任务执行"""
        self._stop_requested = True
        self.logger.info("已请求停止任务执行")
    
    def _execute_single_task(self, task: Task) -> Optional[float]:
        """执行单个任务
        
        Args:
            task: 任务对象
            
        Returns:
            日均值结果，如果失败返回None
            
        需求：6.2
        """
        if not self.scraper:
            return None
        
        # 调用scraper的方法获取数据
        # 这里假设scraper有一个fetch_annual_average方法
        try:
            result = self.scraper.fetch_annual_average(
                keyword=task.keyword,
                city_code=task.city_code,
                year=task.year
            )
            return result
        except Exception as e:
            raise e
    
    def get_progress(self) -> Dict[str, Any]:
        """获取任务执行进度
        
        Returns:
            进度信息字典
            
        需求：6.4
        """
        if not self.tasks:
            return {
                'total': 0,
                'completed': 0,
                'failed': 0,
                'pending': 0,
                'running': 0,
                'progress_percentage': 0.0,
                'current_task': None
            }
        
        # 统计各状态任务数量
        completed = sum(1 for t in self.tasks if t.status == TaskStatus.COMPLETED)
        failed = sum(1 for t in self.tasks if t.status == TaskStatus.FAILED)
        pending = sum(1 for t in self.tasks if t.status == TaskStatus.PENDING)
        running = sum(1 for t in self.tasks if t.status == TaskStatus.RUNNING)
        
        total = len(self.tasks)
        progress_percentage = ((completed + failed) / total * 100) if total > 0 else 0.0
        
        # 当前任务信息
        current_task = None
        if 0 <= self.current_task_index < len(self.tasks):
            task = self.tasks[self.current_task_index]
            current_task = {
                'index': self.current_task_index + 1,
                'keyword': task.keyword,
                'city': task.city,
                'year': task.year,
                'status': task.status.value
            }
        
        return {
            'total': total,
            'completed': completed,
            'failed': failed,
            'pending': pending,
            'running': running,
            'progress_percentage': round(progress_percentage, 2),
            'current_task': current_task
        }
    
    def generate_report(self) -> TaskReport:
        """生成任务执行报告
        
        Returns:
            任务报告对象
            
        需求：6.5
        """
        if not self.tasks:
            return self._generate_empty_report()
        
        # 统计信息
        total_tasks = len(self.tasks)
        completed = sum(1 for t in self.tasks if t.status == TaskStatus.COMPLETED)
        failed = sum(1 for t in self.tasks if t.status == TaskStatus.FAILED)
        success_rate = (completed / total_tasks * 100) if total_tasks > 0 else 0.0
        
        # 失败任务列表
        failed_tasks = [t for t in self.tasks if t.status == TaskStatus.FAILED]
        
        # 时间信息
        start_time = self.start_time or datetime.now()
        end_time = self.end_time or datetime.now()
        duration = end_time - start_time
        
        self.logger.info(
            f"任务报告: 总任务数={total_tasks}, 完成={completed}, "
            f"失败={failed}, 成功率={success_rate:.2f}%, 耗时={duration}"
        )
        
        return TaskReport(
            total_tasks=total_tasks,
            completed=completed,
            failed=failed,
            success_rate=round(success_rate, 2),
            start_time=start_time,
            end_time=end_time,
            duration=duration,
            failed_tasks=failed_tasks
        )
    
    def _generate_empty_report(self) -> TaskReport:
        """生成空报告
        
        Returns:
            空的任务报告
        """
        now = datetime.now()
        return TaskReport(
            total_tasks=0,
            completed=0,
            failed=0,
            success_rate=0.0,
            start_time=now,
            end_time=now,
            duration=timedelta(0),
            failed_tasks=[]
        )
    
    def get_tasks(self) -> List[Task]:
        """获取所有任务
        
        Returns:
            任务列表
        """
        return self.tasks.copy()
    
    def get_task_count(self) -> int:
        """获取任务总数
        
        Returns:
            任务数量
        """
        return len(self.tasks)
    
    def clear_tasks(self) -> None:
        """清空所有任务"""
        self.tasks = []
        self.current_task_index = 0
        self.start_time = None
        self.end_time = None
