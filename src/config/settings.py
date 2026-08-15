"""
配置模块 - 全局设置和常量定义

遵循单一职责原则，集中管理应用配置
"""
import os
import sys
from pathlib import Path
from typing import Optional

# ================ 路径配置 ================

def get_base_path() -> Path:
    """获取应用程序基础路径"""
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return Path(__file__).parent.parent.parent

def get_data_path() -> Path:
    """获取跨平台的数据存储路径"""
    home = Path.home()
    if sys.platform == 'win32':
        data_dir = home / 'AppData' / 'Local' / 'StickyNotes'
    else:
        data_dir = home / '.local' / 'share' / 'StickyNotes'
    return data_dir / 'notes.json'

def ensure_data_dir() -> Path:
    """确保数据目录存在，返回数据文件路径"""
    data_path = get_data_path()
    data_path.parent.mkdir(parents=True, exist_ok=True)
    return data_path

# 基础路径
BASE_PATH = get_base_path()
DATA_PATH = get_data_path()

# 资源路径
FONT_PATH = BASE_PATH / 'msyh.ttc'
ICON_PATH = BASE_PATH / 'shm.png'
QR_CODE_PATH = BASE_PATH / 'skm.jpg'

# ================ 应用配置 ================

VERSION = "2.5.1"
UPDATE_URL = "https://env-00jxhjxyorn6.normal.cloudstatic.cn/update.json"
DOWNLOAD_URL = "https://env-00jxhjxyorn6.normal.cloudstatic.cn/xmbq.zip"

# 窗口配置
DEFAULT_WIDTH = 400
DEFAULT_HEIGHT = 400
MIN_HEIGHT = 200
MAX_HEIGHT = 800
DEFAULT_ALPHA = 0.95

# ================ 现代配色方案 ================

# 便签纸颜色（柔和的马卡龙色系 - 优化版）
NOTE_COLORS = {
    'yellow': {
        'name': '经典黄',
        'paper': '#FFF8E1',
        'paper_dark': '#FFD54F',
        'text': '#5D4037',
        'header': '#FF9800',
        'header_text': '#FFFFFF',
    },
    'green': {
        'name': '薄荷绿',
        'paper': '#E8F5E9',
        'paper_dark': '#81C784',
        'text': '#2E7D32',
        'header': '#2196F3',
        'header_text': '#FFFFFF',
    },
    'blue': {
        'name': '天空蓝',
        'paper': '#E3F2FD',
        'paper_dark': '#64B5F6',
        'text': '#1565C0',
        'header': '#1976D2',
        'header_text': '#FFFFFF',
    },
    'pink': {
        'name': '樱花粉',
        'paper': '#FCE4EC',
        'paper_dark': '#F48FB1',
        'text': '#C2185B',
        'header': '#EC407A',
        'header_text': '#FFFFFF',
    },
    'purple': {
        'name': '薰衣草',
        'paper': '#F3E5F5',
        'paper_dark': '#CE93D8',
        'text': '#7B1FA2',
        'header': '#7C4DFF',
        'header_text': '#FFFFFF',
    },
    'orange': {
        'name': '蜜桃橙',
        'paper': '#FFF3E0',
        'paper_dark': '#FFCC80',
        'text': '#E65100',
        'header': '#FF7043',
        'header_text': '#FFFFFF',
    },
    'gray': {
        'name': '简约灰',
        'paper': '#FAFAFA',
        'paper_dark': '#BDBDBD',
        'text': '#424242',
        'header': '#616161',
        'header_text': '#FFFFFF',
    },
}

# 默认颜色
DEFAULT_COLOR = 'green'

COLORS = {
    'default_bg': NOTE_COLORS[DEFAULT_COLOR]['paper'],
    'complete_bg': NOTE_COLORS[DEFAULT_COLOR]['paper'],
    'pin': '#FF5722',
    'text': NOTE_COLORS[DEFAULT_COLOR]['text'],
    'reminder_bg': '#FFF8E1',
    'header_bg': NOTE_COLORS[DEFAULT_COLOR]['header'],
    'header_text': NOTE_COLORS[DEFAULT_COLOR]['header_text'],
}

# 状态标记
STATUS_MARKERS = {
    '☐': ('normal', '未完成', 'status_normal'),
    '🔄': ('in_progress', '进行中', 'status_in_progress'),
    '❗': ('important', '重要', 'status_important'),
    '☑': ('completed', '已完成', 'status_completed'),
    '❌': ('cancelled', '已取消', 'status_cancelled'),
    '⏳': ('pending', '待审核', 'status_pending'),
    '📅': ('postponed', '已延期', 'status_postponed'),
    '⚠️': ('high_priority', '高优先级', 'status_high_priority'),
    '🔍': ('review', '待复查', 'status_review'),
    '💡': ('idea', '想法', 'status_idea')
}

# 重复间隔选项
REPEAT_INTERVALS = {
    'none': '不重复',
    'daily': '每天',
    'weekly': '每周',
    'monthly': '每月'
}

# ================ 日志配置 ================

LOGGING_CONFIG = {
    'level': 'ERROR',
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
}

# ================ 快捷键配置 ================

SHORTCUTS = {
    'bold': '<Control-b>',
    'italic': '<Control-i>',
    'underline': '<Control-u>'
}

# ================ 快捷方式配置 ================
# 默认快捷方式列表，可以是exe路径或任意可执行程序
DEFAULT_SHORTCUTS = [
    {'name': '📁 文件资源管理器', 'path': 'explorer.exe', 'args': ''},
    {'name': '🔧 CMD 命令行', 'path': 'cmd.exe', 'args': ''},
]
