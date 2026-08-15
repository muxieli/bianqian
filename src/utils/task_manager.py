"""
任务管理模块 - 专业的任务管理逻辑

提供任务解析、统计、状态管理等专业功能
"""
from typing import List, Dict, Tuple, Optional
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
import re


class TaskStatus(Enum):
    """任务状态枚举"""
    NORMAL = 'normal'           # 未完成
    IN_PROGRESS = 'in_progress' # 进行中
    IMPORTANT = 'important'     # 重要
    COMPLETED = 'completed'     # 已完成
    CANCELLED = 'cancelled'     # 已取消
    PENDING = 'pending'         # 待审核
    POSTPONED = 'postponed'     # 已延期
    HIGH_PRIORITY = 'high_priority'  # 高优先级
    REVIEW = 'review'           # 待复查
    IDEA = 'idea'               # 想法


class TaskPriority(Enum):
    """任务优先级枚举"""
    LOW = 'low'
    MEDIUM = 'medium'
    HIGH = 'high'
    URGENT = 'urgent'


@dataclass
class Task:
    """
    任务数据类
    
    代表一个任务项，包含状态、内容、优先级、截止日期等信息
    """
    line_num: int
    status: TaskStatus
    content: str
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: Optional[datetime] = None
    reminder_time: Optional[datetime] = None
    tags: List[str] = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []
    
    @property
    def is_completed(self) -> bool:
        """任务是否已完成"""
        return self.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)
    
    @property
    def is_active(self) -> bool:
        """任务是否处于活动状态"""
        return self.status not in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)


class TaskManager:
    """
    任务管理器
    
    提供专业的任务解析、统计和管理功能
    """
    
    # 状态标记映射
    STATUS_MARKERS: Dict[str, TaskStatus] = {
        '☐': TaskStatus.NORMAL,
        '☑': TaskStatus.COMPLETED,
        '🔄': TaskStatus.IN_PROGRESS,
        '❗': TaskStatus.IMPORTANT,
        '❌': TaskStatus.CANCELLED,
        '⏳': TaskStatus.PENDING,
        '📅': TaskStatus.POSTPONED,
        '⚠️': TaskStatus.HIGH_PRIORITY,
        '🔍': TaskStatus.REVIEW,
        '💡': TaskStatus.IDEA,
    }
    
    # 状态标签配置
    STATUS_STYLES: Dict[TaskStatus, Dict] = {
        TaskStatus.NORMAL: {'foreground': '#333333'},
        TaskStatus.COMPLETED: {'foreground': '#757575', 'overstrike': True},
        TaskStatus.IN_PROGRESS: {'foreground': '#F57C00', 'font': ('Microsoft YaHei', 12, 'bold')},
        TaskStatus.IMPORTANT: {'foreground': '#D32F2F', 'font': ('Microsoft YaHei', 12, 'bold')},
        TaskStatus.CANCELLED: {'foreground': '#9E9E9E', 'overstrike': True},
        TaskStatus.PENDING: {'foreground': '#1976D2'},
        TaskStatus.POSTPONED: {'foreground': '#1976D2'},
        TaskStatus.HIGH_PRIORITY: {'foreground': '#E65100', 'font': ('Microsoft YaHei', 12, 'bold')},
        TaskStatus.REVIEW: {'foreground': '#7B1FA2'},
        TaskStatus.IDEA: {'foreground': '#388E3C'},
    }
    
    # 优先级标记
    PRIORITY_MARKERS = {
        '!!!': TaskPriority.URGENT,
        '!!': TaskPriority.HIGH,
        '!': TaskPriority.MEDIUM,
    }
    
    # 截止日期正则模式
    DUE_DATE_PATTERN = re.compile(r'(?:截止|到期|deadline)\s*[:：]\s*(\d{4}-\d{2}-\d{2}|\d{2}-\d{2})')
    
    @classmethod
    def get_marker_by_status(cls, status: TaskStatus) -> str:
        """根据状态获取对应的标记符号"""
        for marker, task_status in cls.STATUS_MARKERS.items():
            if task_status == status:
                return marker
        return '☐'
    
    @classmethod
    def parse_line(cls, line_content: str, line_num: int) -> Optional[Task]:
        """
        解析一行文本为任务对象
        
        Args:
            line_content: 行内容
            line_num: 行号
            
        Returns:
            Task对象，如果不是任务行则返回None
        """
        line_content = line_content.strip()
        
        if not line_content:
            return None
        
        # 检查是否以状态标记开头
        first_char = line_content[0]
        
        if first_char not in cls.STATUS_MARKERS:
            return None
        
        status = cls.STATUS_MARKERS[first_char]
        content = line_content[1:].strip()
        
        # 解析优先级
        priority = cls._parse_priority(content)
        
        # 解析截止日期
        due_date = cls._parse_due_date(content)
        
        # 提取标签
        tags = cls._extract_tags(content)
        
        # 清理内容（移除优先级标记和日期标记）
        content = cls._clean_content(content)
        
        return Task(
            line_num=line_num,
            status=status,
            content=content,
            priority=priority,
            due_date=due_date,
            tags=tags
        )
    
    @classmethod
    def _parse_priority(cls, content: str) -> TaskPriority:
        """从内容中解析优先级"""
        for marker, priority in cls.PRIORITY_MARKERS.items():
            if content.startswith(marker):
                return priority
        return TaskPriority.MEDIUM
    
    @classmethod
    def _parse_due_date(cls, content: str) -> Optional[datetime]:
        """从内容中解析截止日期"""
        match = cls.DUE_DATE_PATTERN.search(content)
        if match:
            date_str = match.group(1)
            try:
                if len(date_str) == 5:  # MM-DD 格式
                    year = datetime.now().year
                    return datetime.strptime(f"{year}-{date_str}", '%Y-%m-%d')
                elif len(date_str) == 10:  # YYYY-MM-DD 格式
                    return datetime.strptime(date_str, '%Y-%m-%d')
            except ValueError:
                pass
        return None
    
    @classmethod
    def _extract_tags(cls, content: str) -> List[str]:
        """从内容中提取标签（以#开头的单词）"""
        tags = re.findall(r'#(\w+)', content)
        return [tag.lower() for tag in tags]
    
    @classmethod
    def _clean_content(cls, content: str) -> str:
        """清理任务内容，移除优先级标记和日期标记"""
        # 移除优先级标记
        for marker in cls.PRIORITY_MARKERS.keys():
            if content.startswith(marker):
                content = content[len(marker):].strip()
                break
        
        # 移除日期标记
        content = cls.DUE_DATE_PATTERN.sub('', content)
        
        # 移除标签
        content = re.sub(r'#\w+', '', content)
        
        return content.strip()
    
    @classmethod
    def parse_content(cls, content: str) -> List[Task]:
        """
        解析整个便签内容为任务列表
        
        Args:
            content: 便签文本内容
            
        Returns:
            Task对象列表
        """
        tasks = []
        lines = content.split('\n')
        
        for idx, line in enumerate(lines, 1):
            task = cls.parse_line(line, idx)
            if task:
                tasks.append(task)
        
        return tasks
    
    @classmethod
    def get_task_stats(cls, tasks: List[Task]) -> Dict[str, int]:
        """
        获取任务统计信息
        
        Args:
            tasks: 任务列表
            
        Returns:
            统计字典，包含各状态的任务数量
        """
        stats = {
            'total': len(tasks),
            'completed': 0,
            'in_progress': 0,
            'pending': 0,
            'high_priority': 0,
            'overdue': 0,
        }
        
        now = datetime.now()
        
        for task in tasks:
            if task.status == TaskStatus.COMPLETED:
                stats['completed'] += 1
            elif task.status == TaskStatus.IN_PROGRESS:
                stats['in_progress'] += 1
            elif task.status == TaskStatus.PENDING:
                stats['pending'] += 1
            
            if task.status in (TaskStatus.HIGH_PRIORITY, TaskStatus.IMPORTANT):
                stats['high_priority'] += 1
            
            # 检查是否过期
            if task.due_date and task.due_date < now and not task.is_completed:
                stats['overdue'] += 1
        
        stats['active'] = stats['total'] - stats['completed']
        
        return stats
    
    @classmethod
    def format_stats(cls, stats: Dict[str, int]) -> str:
        """
        格式化统计信息为显示字符串
        
        Args:
            stats: 统计字典
            
        Returns:
            格式化的显示字符串
        """
        if stats['total'] == 0:
            return "暂无任务"
        
        completed_rate = int((stats['completed'] / stats['total']) * 100)
        parts = [
            f"任务: {stats['completed']}/{stats['total']}",
            f"完成率: {completed_rate}%"
        ]
        
        if stats['high_priority'] > 0:
            parts.append(f"高优先级: {stats['high_priority']}")
        
        if stats['overdue'] > 0:
            parts.append(f"⚠️ 过期: {stats['overdue']}")
        
        return ' | '.join(parts)
    
    @classmethod
    def filter_tasks(cls, tasks: List[Task], **filters) -> List[Task]:
        """
        根据条件过滤任务
        
        Args:
            tasks: 任务列表
            filters: 过滤条件（status, priority, is_completed, has_due_date, overdue）
            
        Returns:
            过滤后的任务列表
        """
        filtered = tasks.copy()
        
        if 'status' in filters:
            filtered = [t for t in filtered if t.status == filters['status']]
        
        if 'priority' in filters:
            filtered = [t for t in filtered if t.priority == filters['priority']]
        
        if 'is_completed' in filters:
            filtered = [t for t in filtered if t.is_completed == filters['is_completed']]
        
        if 'has_due_date' in filters:
            if filters['has_due_date']:
                filtered = [t for t in filtered if t.due_date is not None]
            else:
                filtered = [t for t in filtered if t.due_date is None]
        
        if 'overdue' in filters:
            now = datetime.now()
            if filters['overdue']:
                filtered = [t for t in filtered if t.due_date and t.due_date < now and not t.is_completed]
            else:
                filtered = [t for t in filtered if not (t.due_date and t.due_date < now and not t.is_completed)]
        
        return filtered
    
    @classmethod
    def sort_tasks(cls, tasks: List[Task], by: str = 'priority') -> List[Task]:
        """
        对任务列表排序
        
        Args:
            tasks: 任务列表
            by: 排序字段（priority, due_date, status, line_num）
            
        Returns:
            排序后的任务列表
        """
        priority_order = {
            TaskPriority.URGENT: 0,
            TaskPriority.HIGH: 1,
            TaskPriority.MEDIUM: 2,
            TaskPriority.LOW: 3,
        }
        
        status_order = {
            TaskStatus.HIGH_PRIORITY: 0,
            TaskStatus.IMPORTANT: 1,
            TaskStatus.IN_PROGRESS: 2,
            TaskStatus.PENDING: 3,
            TaskStatus.POSTPONED: 4,
            TaskStatus.REVIEW: 5,
            TaskStatus.IDEA: 6,
            TaskStatus.NORMAL: 7,
            TaskStatus.COMPLETED: 8,
            TaskStatus.CANCELLED: 9,
        }
        
        if by == 'priority':
            return sorted(tasks, key=lambda t: priority_order.get(t.priority, 99))
        elif by == 'due_date':
            return sorted(tasks, key=lambda t: t.due_date if t.due_date else datetime.max)
        elif by == 'status':
            return sorted(tasks, key=lambda t: status_order.get(t.status, 99))
        elif by == 'line_num':
            return sorted(tasks, key=lambda t: t.line_num)
        else:
            return tasks