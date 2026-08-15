"""
便签窗口组件 - StickyNote类

采用现代简约设计，类似 macOS Stickies 风格
"""
import tkinter as tk
from tkinter import ttk, messagebox, colorchooser, filedialog
from PIL import Image, ImageTk
from datetime import datetime, timedelta
import logging
import os
import re
import subprocess
import urllib.parse

from src.config.settings import (
    DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_HEIGHT, MAX_HEIGHT,
    DEFAULT_ALPHA, COLORS, STATUS_MARKERS, SHORTCUTS, NOTE_COLORS, DEFAULT_COLOR, VERSION, REPEAT_INTERVALS, DEFAULT_SHORTCUTS
)
from src.utils.helpers import open_file_directory, open_url
from src.utils.task_manager import TaskManager

logger = logging.getLogger(__name__)


class StickyNote(tk.Toplevel):
    """
    便签窗口类 - 现代简约风格
    """

    def __init__(self, app, x=None, y=None):
        super().__init__(app.root)
        self.app = app

        # 核心属性
        self.note_id = None
        self.is_pinned = False
        self.current_height = DEFAULT_HEIGHT
        self.current_width = DEFAULT_WIDTH
        self.current_alpha = DEFAULT_ALPHA
        self.is_completed = False
        self.create_time = datetime.now()
        self.last_modified = self.create_time

        # 颜色主题
        self.color_theme = DEFAULT_COLOR
        self.bg_color = NOTE_COLORS[DEFAULT_COLOR]['paper']
        self.default_bg_color = self.bg_color  # 添加默认背景色属性
        self.header_bg = NOTE_COLORS[DEFAULT_COLOR]['header']
        self.text_color = NOTE_COLORS[DEFAULT_COLOR]['text']

        # 数据属性
        self.reminders = []
        self.line_reminders = {}
        self.attached_files = []
        self._file_map = {}
        self.images = []

        # 侧边栏状态 - 默认不显示
        self.sidebar_visible = False
        self.sidebar_width = 120

        # 窗口配置
        self._configure_window()

        # UI组件
        self._create_widgets()
        self._bind_events()

        # 初始位置
        self._set_initial_position(x, y)

    def _configure_window(self):
        """配置窗口属性 - 无边框设计，2px彩色边"""
        self.overrideredirect(True)
        self.attributes('-topmost', self.is_pinned)
        self.attributes('-alpha', self.current_alpha)
        self.geometry(f'{self.current_width}x{self.current_height}')
        self.resizable(True, True)
        self.configure(bg=self.header_bg)

        self._setup_window_style()

        self.protocol("WM_DELETE_WINDOW", self.close_note)

    def _create_widgets(self):
        """创建UI组件"""
        self.container = tk.Frame(self, bg=self.bg_color, bd=0, highlightthickness=0)
        self.container.pack(expand=True, fill='both', padx=2, pady=2)

        self.resize_grip = tk.Label(
            self, text='◢', font=('Arial', 7),
            fg=self.header_bg, bg=self.header_bg, cursor='bottom_right_corner'
        )
        self.resize_grip.place(relx=1.0, rely=1.0, anchor='se')
        self.resize_grip.bind('<B1-Motion>', self._on_resize)
        self.resize_grip.bind('<Button-1>', lambda e: None)
        self._resize_data = {}

        # body_frame: 侧边栏 + 主内容
        self.body_frame = tk.Frame(self.container, bg=self.bg_color)
        self.body_frame.pack(fill='both', expand=True)

        self._create_sidebar()

        # 主内容区
        self.main_frame = tk.Frame(self.body_frame, bg=self.bg_color)
        self.main_frame.pack(side='left', fill='both', expand=True)

        self._create_header()
        self._create_text_area()
        self._create_bottom_bar()
        self._create_context_menu()

    def _create_header(self):
        """创建顶部工具栏 - 现代简约风格"""
        # 创建header容器
        self.header = tk.Frame(
            self.main_frame, 
            bg=self.header_bg, 
            height=38,
            highlightthickness=0
        )
        self.header.pack(fill='x', padx=0, pady=0)
        self.header.pack_propagate(False)

        # 左侧：图钉按钮
        pin_color = '#FF6B6B' if self.is_pinned else 'white'
        self.pin_btn = tk.Label(
            self.header, text='📌', font=('Arial', 13),
            fg=pin_color, bg=self.header_bg, cursor='hand2'
        )
        self.pin_btn.pack(side='left', padx=(12, 8))
        self.pin_btn.bind('<Button-1>', lambda e: self.toggle_pin())
        # 添加悬停效果
        self.pin_btn.bind('<Enter>', lambda e: self.pin_btn.config(bg=self._get_darker_color(self.header_bg), pady=3))
        self.pin_btn.bind('<Leave>', lambda e: self.pin_btn.config(bg=self.header_bg, pady=0))

        # 侧边栏折叠按钮
        self.sidebar_toggle = tk.Label(
            self.header, text='☰', font=('Arial', 13),
            fg='white', bg=self.header_bg, cursor='hand2', padx=6
        )
        self.sidebar_toggle.pack(side='left', padx=(4, 0))
        self.sidebar_toggle.bind('<Button-1>', self._toggle_sidebar)
        self.sidebar_toggle.bind('<Enter>', lambda e: self.sidebar_toggle.config(bg=self._get_darker_color(self.header_bg)))
        self.sidebar_toggle.bind('<Leave>', lambda e: self.sidebar_toggle.config(bg=self.header_bg))

        # 标题：灵猫便签
        self.title_label = tk.Label(
            self.header, text='灵猫便签', font=('Microsoft YaHei', 10, 'bold'),
            fg='white', bg=self.header_bg
        )
        self.title_label.pack(side='left', padx=(0, 10))

        # 版本号
        self.version_label = tk.Label(
            self.header, text=f'v{VERSION}', font=('Microsoft YaHei', 8),
            fg='#E3F2FD', bg=self.header_bg
        )
        self.version_label.pack(side='left')

        # 中间空白（用于拖拽）
        center_frame = tk.Frame(self.header, bg=self.header_bg)
        center_frame.pack(side='left', expand=True)

        # 添加拖拽功能
        self.header.bind('<Button-1>', self._start_drag)
        center_frame.bind('<Button-1>', self._start_drag)
        self.title_label.bind('<Button-1>', self._start_drag)

        # 右侧工具按钮
        btn_frame = tk.Frame(self.header, bg=self.header_bg)
        btn_frame.pack(side='right', padx=4)

        buttons = [
            ('🎨', '主题', self.show_theme_menu),
            ('📎', '附件', self.add_file),
            ('📷', '图片', self.insert_image),
            ('💾', '导出', self.export_note),
        ]

        for icon, tooltip, cmd in buttons:
            btn = tk.Label(
                btn_frame, text=icon, font=('Arial', 12),
                fg='white', bg=self.header_bg, cursor='hand2',
                padx=7, pady=2
            )
            btn.pack(side='left')
            btn.bind('<Button-1>', cmd)
            # 添加悬停效果
            btn.bind('<Enter>', lambda e, b=btn: b.config(bg=self._get_darker_color(self.header_bg), pady=4))
            btn.bind('<Leave>', lambda e, b=btn: b.config(bg=self.header_bg, pady=2))

        # 关闭按钮 - 关闭当前便签（不删除）
        self.close_btn = tk.Label(
            self.header, text='✕', font=('Arial', 11, 'bold'),
            fg='white', bg=self.header_bg, cursor='hand2',
            padx=9, pady=2
        )
        self.close_btn.pack(side='right')
        self.close_btn.bind('<Button-1>', lambda e: self.close_note())
        # 关闭按钮悬停效果（红色背景）
        self.close_btn.bind('<Enter>', lambda e: self.close_btn.config(bg='#E53935', pady=4))
        self.close_btn.bind('<Leave>', lambda e: self.close_btn.config(bg=self.header_bg, pady=2))

    def _get_darker_color(self, color):
        """获取颜色的稍暗版本，用于悬停效果"""
        try:
            # 去除可能的#号
            color = color.lstrip('#')
            r = int(color[0:2], 16)
            g = int(color[2:4], 16)
            b = int(color[4:6], 16)
            # 降低亮度
            factor = 0.85
            r = max(0, int(r * factor))
            g = max(0, int(g * factor))
            b = max(0, int(b * factor))
            return f'#{r:02x}{g:02x}{b:02x}'
        except:
            return '#444444'

    def _setup_window_style(self):
        """设置窗口样式"""
        # 初始化拖拽数据
        self._drag_data = {'x': 0, 'y': 0}

    def _start_drag(self, event):
        """开始拖拽窗口"""
        self._drag_data['x'] = event.x_root
        self._drag_data['y'] = event.y_root
        self.bind('<Motion>', self._on_drag)
        self.bind('<ButtonRelease>', self._stop_drag)

    def _on_drag(self, event):
        """拖拽窗口"""
        deltax = event.x_root - self._drag_data['x']
        deltay = event.y_root - self._drag_data['y']
        x = self.winfo_x() + deltax
        y = self.winfo_y() + deltay
        self.geometry(f'+{x}+{y}')
        self._drag_data['x'] = event.x_root
        self._drag_data['y'] = event.y_root

    def _stop_drag(self, event):
        """停止拖拽"""
        self.unbind('<Motion>')
        self.unbind('<ButtonRelease>')

    def _on_resize(self, event):
        """拖拽右下角缩放窗口"""
        x = self.winfo_pointerx() - self.winfo_rootx()
        y = self.winfo_pointery() - self.winfo_rooty()
        w = max(200, x)
        h = max(MIN_HEIGHT, y)
        self.geometry(f'{w}x{h}')
        self.current_width = w
        self.current_height = h

    def _create_text_area(self):
        """创建文本编辑区域"""
        self.text = tk.Text(
            self.main_frame,
            wrap=tk.WORD,
            bd=0,
            bg=self.bg_color,
            fg=self.text_color,
            font=('Microsoft YaHei', 12),
            padx=16,
            pady=12,
            tabs=('1c', 'center'),
            height=1,
            highlightthickness=0,
            relief='flat',
            selectbackground=self.header_bg,
            selectforeground='white',
            insertbackground=self.text_color,
            insertwidth=2,
            spacing1=3,
            spacing2=1,
            spacing3=3
        )
        self.text.pack(expand=True, fill='both', padx=0, pady=0)

        self._configure_tags()

    def _configure_tags(self):
        """配置文本标签样式 - 高可见度状态标记"""
        self.text.tag_config('file', foreground='#1976D2', underline=1)
        self.text.tag_config('hidden', elide=True)

        # 状态标签 - 增强可见性（加粗 + 彩色）
        status_tag_styles = {
            'status_normal':    {'foreground': '#333333'},
            'status_completed': {'foreground': '#43A047', 'overstrike': True, 'font': ('Microsoft YaHei', 12)},
            'status_in_progress': {'foreground': '#FF8F00', 'font': ('Microsoft YaHei', 12, 'bold')},
            'status_important': {'foreground': '#D32F2F', 'font': ('Microsoft YaHei', 12, 'bold')},
            'status_cancelled': {'foreground': '#BDBDBD', 'overstrike': True, 'font': ('Microsoft YaHei', 12)},
            'status_pending':  {'foreground': '#1565C0', 'font': ('Microsoft YaHei', 12, 'bold')},
            'status_postponed': {'foreground': '#00838F', 'font': ('Microsoft YaHei', 12, 'bold')},
            'status_high_priority': {'foreground': '#E65100', 'font': ('Microsoft YaHei', 12, 'bold')},
            'status_review':   {'foreground': '#7B1FA2', 'font': ('Microsoft YaHei', 12, 'bold')},
            'status_idea':     {'foreground': '#2E7D32', 'font': ('Microsoft YaHei', 12, 'italic')},
        }
        for tag_name, style in status_tag_styles.items():
            self.text.tag_configure(tag_name, **style)

        # 兼容旧逻辑：使用任务管理器中的状态样式配置
        for status, style in TaskManager.STATUS_STYLES.items():
            self.text.tag_configure(status.value, **style)

    def _create_bottom_bar(self):
        """创建底部状态栏 - 现代风格"""
        self.bottom_bar = tk.Frame(self.main_frame, bg=self.header_bg, height=26)
        self.bottom_bar.pack(side='bottom', fill='x', padx=0, pady=0)
        self.bottom_bar.pack_propagate(False)

        # 左侧：官网链接
        self.link_label = tk.Label(
            self.bottom_bar, text='🌐 官网',
            font=('Microsoft YaHei', 8), fg='white',
            bg=self.header_bg, cursor='hand2'
        )
        self.link_label.pack(side='left', padx=12)
        self.link_label.bind('<Button-1>', lambda e: open_url('https://gitee.com/muxieli1985/lingmao-memo'))
        self.link_label.bind('<Enter>', lambda e: self.link_label.config(fg='#E3F2FD'))
        self.link_label.bind('<Leave>', lambda e: self.link_label.config(fg='white'))

        # 中间空白
        tk.Frame(self.bottom_bar, bg=self.header_bg).pack(side='left', expand=True)

        # 右侧：时间和状态
        self.status_label = tk.Label(
            self.bottom_bar, text=self._get_status_str(),
            font=('Microsoft YaHei', 8), fg='white', bg=self.header_bg
        )
        self.status_label.pack(side='right', padx=(0, 12))

        self.time_label = tk.Label(
            self.bottom_bar, text=self._get_time_str(),
            font=('Microsoft YaHei', 8), fg='white', bg=self.header_bg
        )
        self.time_label.pack(side='right', padx=12)

    def _create_context_menu(self):
        """创建右键上下文菜单"""
        self.menu = tk.Menu(self, tearoff=0, bg='white', fg='#333333',
                           activebackground=self.header_bg, activeforeground='white')

        if self.app is not None:
            self.menu.add_command(label="✚ 新建便签", command=self.app.create_note)
        self.menu.add_command(label="👁 隐藏便签", command=self.withdraw)
        self.menu.add_separator()

        # 编辑
        self.menu.add_command(label="📋 复制", command=lambda: self.text.event_generate('<<Copy>>'))
        self.menu.add_command(label="✂️ 剪切", command=lambda: self.text.event_generate('<<Cut>>'))
        self.menu.add_command(label="📄 粘贴", command=lambda: self.text.event_generate('<<Paste>>'))
        self.menu.add_command(label="🗑 删除本行", command=self.delete_current_line)
        self.menu.add_separator()

        # 格式
        format_menu = tk.Menu(self.menu, tearoff=0, bg='white', fg='#333333')
        format_menu.add_command(label="🔤 增大字体", command=lambda: self.change_font_size(1))
        format_menu.add_command(label="🔡 减小字体", command=lambda: self.change_font_size(-1))
        format_menu.add_separator()
        format_menu.add_command(label="🎨 文字颜色", command=self.change_text_color)
        format_menu.add_command(label="🖌 背景颜色", command=self.choose_bg_color)
        format_menu.add_separator()
        format_menu.add_command(label="𝐁 加粗", command=lambda: self.toggle_format('bold'))
        format_menu.add_command(label="𝐼 斜体", command=lambda: self.toggle_format('italic'))
        format_menu.add_command(label="𝐔̲ 下划线", command=lambda: self.toggle_format('underline'))
        self.menu.add_cascade(label="✏️ 格式设置", menu=format_menu)

        # 窗口
        window_menu = tk.Menu(self.menu, tearoff=0, bg='white', fg='#333333')
        window_menu.add_command(label="👻 调整透明度", command=self.show_transparency_dialog)
        window_menu.add_command(label="📏 调整高度", command=self.show_height_dialog)
        self.menu.add_cascade(label="⚙️ 窗口设置", menu=window_menu)

        # 提醒
        self.menu.add_separator()
        self.menu.add_command(label="⏰ 设置提醒", command=self.set_reminder)
        self.menu.add_command(label="📋 管理提醒", command=self.manage_reminders)

        # 其他
        self.menu.add_separator()
        self.menu.add_command(label="❤️ 赞助作者", command=self.open_sponsor_window)
        self.menu.add_command(label="🗑 删除便签", command=self.confirm_delete)

    # ============ 侧边栏工具栏 ============

    def _create_sidebar(self):
        """创建左侧工具栏"""
        self._side_bg = self._get_sidebar_bg()
        self._side_hover_bg = self._get_darker_color(self._side_bg)
        side_bg = self._side_bg

        self.sidebar = tk.Frame(self.body_frame, bg=side_bg, width=self.sidebar_width, highlightthickness=0)
        if self.sidebar_visible:
            self.sidebar.pack(side='left', fill='y')
            self.sidebar.pack_propagate(False)

        btn_style = {'font': ('Microsoft YaHei', 8), 'cursor': 'hand2',
                     'bg': side_bg, 'anchor': 'w', 'padx': 6, 'pady': 3}

        tools = [
            ('⏰ 定时关机', self._show_shutdown_dialog),
            ('🔍 文件查找', self._show_file_search),
            ('🧮 计算器', self._open_calculator),
            ('✂️ 截图工具', self._open_snipping),
        ]
        for label, cmd in tools:
            btn = tk.Label(self.sidebar, text=label, **btn_style)
            btn.pack(fill='x', padx=2)
            btn.bind('<Button-1>', lambda e, c=cmd: c())
            btn.bind('<Enter>', lambda e, b=btn: b.config(bg=self._side_hover_bg))
            btn.bind('<Leave>', lambda e, b=btn: b.config(bg=side_bg))

        sep = tk.Frame(self.sidebar, bg='#CCC', height=1)
        sep.pack(fill='x', padx=8, pady=(6, 4))

        self._create_shortcuts_section(side_bg)

        sep2 = tk.Frame(self.sidebar, bg='#CCC', height=1)
        sep2.pack(fill='x', padx=8, pady=(6, 4))

        tk.Label(self.sidebar, text='🤖 AI 助手', font=('Microsoft YaHei', 9, 'bold'),
                fg='#333', bg=side_bg, anchor='w', padx=6).pack(fill='x', pady=(2, 2))

        ai_combobox_frame = tk.Frame(self.sidebar, bg=side_bg)
        ai_combobox_frame.pack(fill='x', padx=4, pady=(0, 2))
        
        ai_var = tk.StringVar(value='DeepSeek')
        self.ai_combobox = ttk.Combobox(ai_combobox_frame, textvariable=ai_var, font=('Microsoft YaHei', 8),
                                       values=['DeepSeek', '豆包'], state='readonly', width=15)
        self.ai_combobox.pack(fill='x')
        
        ai_btn_frame = tk.Frame(self.sidebar, bg=side_bg)
        ai_btn_frame.pack(fill='x', padx=4, pady=(0, 2))
        
        go_btn = tk.Label(ai_btn_frame, text='→ 跳转', font=('Microsoft YaHei', 8, 'bold'),
                         fg='white', bg='#1976D2', cursor='hand2', padx=8, pady=4)
        go_btn.pack(fill='x')
        go_btn.bind('<Button-1>', lambda e: self._open_ai_by_choice())
        go_btn.bind('<Enter>', lambda e: go_btn.config(bg='#1565C0'))
        go_btn.bind('<Leave>', lambda e: go_btn.config(bg='#1976D2'))

    def _create_shortcuts_section(self, side_bg):
        """创建快捷方式区域"""
        header_frame = tk.Frame(self.sidebar, bg=side_bg)
        header_frame.pack(fill='x', padx=4, pady=(0, 2))
        
        tk.Label(header_frame, text='⚡ 快捷方式', font=('Microsoft YaHei', 9, 'bold'),
                fg='#333', bg=side_bg, anchor='w').pack(side='left')
        
        add_btn = tk.Label(header_frame, text='+', font=('Arial', 12, 'bold'),
                         fg='#1976D2', bg=side_bg, cursor='hand2')
        add_btn.pack(side='right')
        add_btn.bind('<Button-1>', lambda e: self._add_shortcut())
        add_btn.bind('<Enter>', lambda e: add_btn.config(fg='#1565C0'))
        add_btn.bind('<Leave>', lambda e: add_btn.config(fg='#1976D2'))
        
        self.shortcuts_frame = tk.Frame(self.sidebar, bg=side_bg)
        self.shortcuts_frame.pack(fill='both', expand=True, padx=2)
        
        self.shortcuts = self._load_shortcuts()
        self._render_shortcuts(side_bg)

    def _load_shortcuts(self):
        """加载快捷方式配置"""
        if self.app and hasattr(self.app, 'shortcuts'):
            return self.app.shortcuts
        return [dict(s) for s in DEFAULT_SHORTCUTS]

    def _save_shortcuts(self):
        """保存快捷方式配置"""
        if self.app:
            self.app.shortcuts = self.shortcuts

    def _render_shortcuts(self, side_bg):
        """渲染快捷方式列表"""
        for widget in self.shortcuts_frame.winfo_children():
            widget.destroy()
        
        hover_bg = self._get_darker_color(side_bg)
        btn_style = {'font': ('Microsoft YaHei', 8), 'cursor': 'hand2',
                     'bg': side_bg, 'anchor': 'w', 'padx': 4, 'pady': 2}
        
        for i, shortcut in enumerate(self.shortcuts):
            btn_frame = tk.Frame(self.shortcuts_frame, bg=side_bg)
            btn_frame.pack(fill='x', padx=2, pady=1)
            
            name_parts = shortcut['name'].split(' ', 1)
            icon = name_parts[0] if len(name_parts) > 1 else '📎'
            label_text = name_parts[1] if len(name_parts) > 1 else shortcut['name']
            
            btn = tk.Label(btn_frame, text=f'{icon} {label_text}', **btn_style)
            btn.pack(side='left', fill='x', expand=True)
            btn.bind('<Button-1>', lambda e, s=shortcut: self._run_shortcut(s))
            btn.bind('<Enter>', lambda e, b=btn: b.config(bg=hover_bg))
            btn.bind('<Leave>', lambda e, b=btn: b.config(bg=side_bg))
            
            del_btn = tk.Label(btn_frame, text='×', font=('Arial', 10),
                             fg='#999', bg=side_bg, cursor='hand2', padx=2)
            del_btn.pack(side='right')
            del_btn.bind('<Button-1>', lambda e, idx=i: self._delete_shortcut(idx))
            del_btn.bind('<Enter>', lambda e: del_btn.config(fg='#E53935'))
            del_btn.bind('<Leave>', lambda e: del_btn.config(fg='#999'))

    def _run_shortcut(self, shortcut):
        """运行快捷方式"""
        try:
            path = shortcut.get('path', '')
            args = shortcut.get('args', '')
            if path:
                full_cmd = f'"{path}" {args}'.strip()
                subprocess.Popen(full_cmd, shell=True)
        except Exception as e:
            logger.error(f"运行快捷方式失败: {e}")

    def _add_shortcut(self):
        """添加快捷方式"""
        file_path = filedialog.askopenfilename(
            title='选择程序',
            filetypes=[('可执行文件', '*.exe'), ('所有文件', '*.*')]
        )
        if file_path:
            name = os.path.basename(file_path).replace('.exe', '')
            shortcut = {'name': f'📎 {name}', 'path': file_path, 'args': ''}
            self.shortcuts.append(shortcut)
            self._save_shortcuts()
            self._render_shortcuts(self._get_sidebar_bg())

    def _delete_shortcut(self, index):
        """删除快捷方式"""
        if 0 <= index < len(self.shortcuts):
            if messagebox.askyesno('确认', '确定要删除这个快捷方式吗？'):
                self.shortcuts.pop(index)
                self._save_shortcuts()
                self._render_shortcuts(self._get_sidebar_bg())

    def _get_sidebar_bg(self):
        """获取侧边栏背景色 - 与便签纸面同色"""
        return self.bg_color

    def _update_sidebar_colors(self):
        """更新侧边栏颜色以匹配主题"""
        self._side_bg = self._get_sidebar_bg()
        self._side_hover_bg = self._get_darker_color(self._side_bg)
        side_bg = self._side_bg
        
        if hasattr(self, 'sidebar'):
            self.sidebar.config(bg=side_bg)
            for child in self.sidebar.winfo_children():
                if isinstance(child, tk.Label) and child != self.sidebar_toggle:
                    try:
                        child.config(bg=side_bg)
                    except Exception:
                        pass
                elif isinstance(child, tk.Frame):
                    child.config(bg=side_bg)
                    for sub in child.winfo_children():
                        if isinstance(sub, tk.Label) and '→ 提问' in (sub.cget('text') or ''):
                            continue
                        try:
                            sub.config(bg=side_bg)
                        except Exception:
                            pass
            if hasattr(self, 'shortcuts_frame'):
                self._render_shortcuts(side_bg)

    def _toggle_sidebar(self, event=None):
        """切换侧边栏显示/隐藏"""
        if self.sidebar_visible:
            self.sidebar.pack_forget()
            self.sidebar_visible = False
            self.sidebar_toggle.config(text='☰')
        else:
            self.sidebar.pack(side='left', fill='y', before=self.main_frame)
            self.sidebar_visible = True
            self.sidebar_toggle.config(text='✕')
        return 'break'

    # ============ 实用工具 ============

    def _show_shutdown_dialog(self):
        """定时关机对话框"""
        dialog = tk.Toplevel(self)
        dialog.title("⏰ 定时关机与系统控制")
        dialog.geometry("380x320")
        dialog.transient(self)
        
        main_frame = tk.Frame(dialog, bg='#FAFAFA')
        main_frame.pack(fill='both', expand=True)
        
        # 标题
        title_label = tk.Label(main_frame, text="⏰ 系统电源控制", font=('Microsoft YaHei', 14, 'bold'),
                              bg='#FAFAFA', fg='#333')
        title_label.pack(pady=(15, 5))
        
        # 即时操作按钮
        action_frame = tk.Frame(main_frame, bg='#FAFAFA')
        action_frame.pack(fill='x', padx=20, pady=(10, 5))
        
        def quick_action(cmd, icon, label, color):
            btn = tk.Label(action_frame, text=f'{icon} {label}', font=('Microsoft YaHei', 9),
                          bg=color, fg='white', cursor='hand2', padx=10, pady=5)
            btn.pack(side='left', padx=3)
            btn.bind('<Button-1>', lambda e: self._execute_system_cmd(cmd, dialog))
            btn.bind('<Enter>', lambda e: btn.config(bg=_get_darker(color)))
            btn.bind('<Leave>', lambda e: btn.config(bg=color))
        
        def _get_darker(color):
            if color == '#E53935':
                return '#C62828'
            elif color == '#1976D2':
                return '#1565C0'
            elif color == '#388E3C':
                return '#2E7D32'
            elif color == '#7B1FA2':
                return '#6A1B9A'
            return color
        
        quick_action('shutdown /s /t 0', '🔌', '立即关机', '#E53935')
        quick_action('shutdown /r /t 0', '🔄', '立即重启', '#1976D2')
        quick_action('shutdown /h', '💤', '休眠', '#7B1FA2')
        quick_action('logoff', '📤', '注销', '#388E3C')
        
        # 分隔线
        sep = tk.Frame(main_frame, bg='#DDD', height=1)
        sep.pack(fill='x', padx=20, pady=10)
        
        # 定时关机
        timer_frame = tk.LabelFrame(main_frame, text="⏱️ 定时关机", font=('Microsoft YaHei', 10),
                                   bg='#FAFAFA', fg='#333', padx=10, pady=5)
        timer_frame.pack(fill='x', padx=20, pady=(5, 10))
        
        time_frame = tk.Frame(timer_frame, bg='#FAFAFA')
        time_frame.pack(pady=5)
        
        tk.Label(time_frame, text="倒计时：", font=('Microsoft YaHei', 9), bg='#FAFAFA').pack(side='left')
        
        hour_var = tk.StringVar(value="0")
        min_var = tk.StringVar(value="30")
        sec_var = tk.StringVar(value="0")
        
        tk.Spinbox(time_frame, from_=0, to=23, textvariable=hour_var, width=3,
                  font=('Microsoft YaHei', 10)).pack(side='left')
        tk.Label(time_frame, text="时", font=('Microsoft YaHei', 9), bg='#FAFAFA').pack(side='left', padx=(0, 5))
        
        tk.Spinbox(time_frame, from_=0, to=59, textvariable=min_var, width=3,
                  font=('Microsoft YaHei', 10)).pack(side='left')
        tk.Label(time_frame, text="分", font=('Microsoft YaHei', 9), bg='#FAFAFA').pack(side='left', padx=(0, 5))
        
        tk.Spinbox(time_frame, from_=0, to=59, textvariable=sec_var, width=3,
                  font=('Microsoft YaHei', 10)).pack(side='left')
        tk.Label(time_frame, text="秒", font=('Microsoft YaHei', 9), bg='#FAFAFA').pack(side='left', padx=(0, 5))
        
        def do_timer_shutdown():
            try:
                h = int(hour_var.get())
                m = int(min_var.get())
                s = int(sec_var.get())
                total_sec = h * 3600 + m * 60 + s
                if total_sec > 0:
                    cmd = f'shutdown /s /t {total_sec}'
                    subprocess.run(cmd, shell=True)
                    tk.messagebox.showinfo('提示', f'已设置定时关机，{h}小时{m}分{s}秒后关机')
                else:
                    tk.messagebox.showwarning('提示', '请设置大于0的时间')
            except Exception as e:
                tk.messagebox.showerror('错误', f'设置失败: {e}')
        
        btn_row = tk.Frame(timer_frame, bg='#FAFAFA')
        btn_row.pack(pady=(0, 5))
        
        set_btn = tk.Label(btn_row, text='✓ 设置定时', font=('Microsoft YaHei', 9, 'bold'),
                          bg='#4CAF50', fg='white', cursor='hand2', padx=12, pady=4)
        set_btn.pack(side='left', padx=3)
        set_btn.bind('<Button-1>', lambda e: do_timer_shutdown())
        set_btn.bind('<Enter>', lambda e: set_btn.config(bg='#388E3C'))
        set_btn.bind('<Leave>', lambda e: set_btn.config(bg='#4CAF50'))
        
        cancel_btn = tk.Label(btn_row, text='✕ 取消关机', font=('Microsoft YaHei', 9, 'bold'),
                             bg='#F44336', fg='white', cursor='hand2', padx=12, pady=4)
        cancel_btn.pack(side='left', padx=3)
        cancel_btn.bind('<Button-1>', lambda e: self._execute_system_cmd('shutdown /a', dialog))
        cancel_btn.bind('<Enter>', lambda e: cancel_btn.config(bg='#C62828'))
        cancel_btn.bind('<Leave>', lambda e: cancel_btn.config(bg='#F44336'))

    def _execute_system_cmd(self, cmd, dialog=None):
        """执行系统命令"""
        try:
            subprocess.run(cmd, shell=True)
            if 'shutdown /a' in cmd:
                tk.messagebox.showinfo('提示', '已取消关机计划')
        except Exception as e:
            tk.messagebox.showerror('错误', f'操作失败: {e}')

    def _show_file_search(self):
        """文件查找"""
        dialog = tk.Toplevel(self)
        dialog.title("🔍 快速查找文件")
        dialog.geometry("500x400")
        dialog.transient(self)
        
        # 主容器
        main_frame = tk.Frame(dialog, bg='#FAFAFA')
        main_frame.pack(fill='both', expand=True)
        
        # 搜索栏
        search_frame = tk.Frame(main_frame, bg='#FAFAFA')
        search_frame.pack(fill='x', padx=15, pady=(15, 10))
        
        tk.Label(search_frame, text="关键词：", font=('Microsoft YaHei', 10), bg='#FAFAFA').pack(side='left')
        entry = tk.Entry(search_frame, font=('Microsoft YaHei', 11), width=30, bd=2, relief='solid')
        entry.pack(side='left', padx=5)
        entry.focus_set()
        
        # 路径选择
        path_frame = tk.Frame(main_frame, bg='#FAFAFA')
        path_frame.pack(fill='x', padx=15, pady=(0, 10))
        
        tk.Label(path_frame, text="搜索范围：", font=('Microsoft YaHei', 9), bg='#FAFAFA', fg='#666').pack(side='left')
        
        search_paths = [
            ('桌面', os.path.join(os.path.expanduser('~'), 'Desktop')),
            ('文档', os.path.join(os.path.expanduser('~'), 'Documents')),
            ('下载', os.path.join(os.path.expanduser('~'), 'Downloads')),
            ('我的电脑', 'C:\\'),
        ]
        
        selected_path = tk.StringVar(value='桌面')
        for name, path in search_paths:
            rb = tk.Radiobutton(path_frame, text=name, variable=selected_path, value=path,
                              font=('Microsoft YaHei', 9), bg='#FAFAFA', activebackground='#FAFAFA')
            rb.pack(side='left', padx=5)
        
        # 结果列表
        result_frame = tk.Frame(main_frame, bg='white', bd=1, relief='solid')
        result_frame.pack(fill='both', expand=True, padx=15, pady=(0, 10))
        
        scrollbar = tk.Scrollbar(result_frame)
        scrollbar.pack(side='right', fill='y')
        
        result_box = tk.Listbox(result_frame, font=('Microsoft YaHei', 9), height=10,
                               yscrollcommand=scrollbar.set, bd=0, highlightthickness=0)
        result_box.pack(fill='both', expand=True)
        scrollbar.config(command=result_box.yview)
        
        # 状态标签
        status_label = tk.Label(main_frame, text="请输入文件名关键词", font=('Microsoft YaHei', 9), 
                               bg='#FAFAFA', fg='#999')
        status_label.pack(pady=(0, 10))
        
        def do_search():
            keyword = entry.get().strip()
            search_dir = selected_path.get()
            status_label.config(text="搜索中...", fg='#1976D2')
            dialog.update()
            
            if not keyword:
                status_label.config(text="请输入文件名关键词", fg='#999')
                return
            
            result_box.delete(0, 'end')
            matches = []
            
            try:
                import glob as gb
                pattern = os.path.join(search_dir, f'*{keyword}*')
                for match in gb.iglob(pattern, recursive=False):
                    if os.path.isfile(match):
                        matches.append(match)
                        result_box.insert('end', os.path.basename(match) + '  →  ' + match)
                    if len(matches) >= 100:
                        break
                        
                if 'Desktop' not in search_dir and 'Documents' not in search_dir:
                    pattern2 = os.path.join(search_dir, '**', f'*{keyword}*', recursive=True)
                    try:
                        for match in gb.iglob(pattern2, recursive=True):
                            if os.path.isfile(match) and match not in matches:
                                matches.append(match)
                                result_box.insert('end', os.path.basename(match) + '  →  ' + match)
                            if len(matches) >= 100:
                                break
                    except:
                        pass
                        
            except Exception as e:
                logger.error(f"文件搜索失败: {e}")
            
            if matches:
                status_label.config(text=f"找到 {len(matches)} 个匹配文件", fg='#4CAF50')
            else:
                result_box.insert('end', "未找到匹配文件，请尝试其他关键词或范围")
                status_label.config(text="未找到结果", fg='#F44336')
        
        def open_selected(event=None):
            sel = result_box.curselection()
            if sel:
                path_info = result_box.get(sel[0])
                if '  →  ' in path_info:
                    path = path_info.split('  →  ')[1].strip()
                    if os.path.exists(path):
                        try:
                            os.startfile(path)
                        except:
                            messagebox.showerror("错误", "无法打开此文件")
        
        entry.bind('<Return>', lambda e: do_search())
        result_box.bind('<Double-Button-1>', open_selected)
        
        # 底部按钮
        btn_frame = tk.Frame(main_frame, bg='#FAFAFA')
        btn_frame.pack(fill='x', padx=15, pady=(0, 10))
        
        search_btn = tk.Button(btn_frame, text="🔍 搜索", font=('Microsoft YaHei', 10),
                              bg='#1976D2', fg='white', bd=0, padx=15, pady=5,
                              cursor='hand2', command=do_search)
        search_btn.pack(side='right')
        
        tk.Label(btn_frame, text="💡 双击结果打开文件", font=('Microsoft YaHei', 8), 
                bg='#FAFAFA', fg='#999').pack(side='left')

    def _open_calculator(self):
        """打开计算器"""
        try:
            subprocess.Popen('calc.exe')
        except Exception:
            messagebox.showwarning("提示", "无法打开计算器")

    def _open_snipping(self):
        """打开截图工具"""
        try:
            subprocess.Popen('SnippingTool.exe', shell=True)
        except Exception:
            try:
                subprocess.Popen('ms-screensketch:', shell=True)
            except Exception:
                messagebox.showwarning("提示", "无法打开截图工具")

    # ============ AI 问答 ============

    def _open_ai_by_choice(self):
        """根据下拉选择打开对应的AI"""
        choice = self.ai_combobox.get()
        if choice == 'DeepSeek':
            open_url('https://chat.deepseek.com/')
        elif choice == '豆包':
            open_url('https://www.doubao.com/')

    def _bind_events(self):
        """绑定事件处理"""
        self.text.bind('<Return>', self.on_return_pressed)
        self.text.bind('<Button-1>', self.on_text_click)
        self.text.bind('<KeyRelease>', self.on_key_release)
        self.text.bind('<Button-3>', self.show_context_menu)
        self.bind('<Configure>', self.on_window_resize)

        # 快捷键
        for action, shortcut in SHORTCUTS.items():
            self.text.bind(shortcut, lambda e, a=action: self.toggle_format(a))

        # 内容优化快捷键
        self.text.bind('<Control-Return>', self.on_ctrl_enter)
        self.text.bind('<Control-Shift-KeyPress-V>', self.on_paste_plain)
        self.text.bind('<Tab>', self.on_tab_pressed)
        self.text.bind('<Shift-Tab>', self.on_shift_tab_pressed)

        # 链接点击
        self.text.tag_bind('url', '<Button-1>', self._on_url_click)
        self.text.tag_bind('url', '<Enter>', self._on_url_enter)
        self.text.tag_bind('url', '<Leave>', self._on_url_leave)
        self.text.tag_config('url', foreground='#1976D2', underline=True)

    def _set_initial_position(self, x, y):
        """设置初始位置"""
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        if x is None or y is None:
            x = (screen_width - self.current_width) // 2
            y = (screen_height - self.current_height) // 2

        x = max(0, min(x, screen_width - self.current_width))
        y = max(0, min(y, screen_height - self.current_height))

        self.geometry(f'+{x}+{y}')

    def _get_time_str(self):
        """获取时间显示字符串"""
        return f"{self.create_time:%m/%d %H:%M}"

    def _get_status_str(self):
        """获取任务状态统计字符串 - 使用专业的任务管理器"""
        content = self.text.get('1.0', 'end-1c')
        tasks = TaskManager.parse_content(content)
        stats = TaskManager.get_task_stats(tasks)
        return TaskManager.format_stats(stats)


    # ============ 状态标签辅助 ============

    def _strip_status_label(self, line_text):
        """从行首剥离状态标记和状态标签文字，返回 (marker, label, rest, indent)"""
        stripped = line_text.lstrip()
        indent = line_text[:len(line_text) - len(stripped)]

        for marker, (_, status_label, _) in STATUS_MARKERS.items():
            if stripped.startswith(marker + ' ' + status_label + ' '):
                return marker, status_label, stripped[len(marker + ' ' + status_label + ' '):], indent
            if stripped.startswith(marker + ' '):
                return marker, '', stripped[len(marker + ' '):], indent
        return None, '', stripped, indent

    def _format_status_line(self, marker, indent, rest_text):
        """格式化带状态标签的行：☐  → 不显示标签，非☐ → 显示标签"""
        if marker == '☐' or marker not in STATUS_MARKERS:
            return f'{indent}{marker} {rest_text}'
        _, status_label, _ = STATUS_MARKERS[marker]
        return f'{indent}{marker} {status_label} {rest_text}'

    # ============ 交互方法 ============

    def toggle_pin(self, event=None):
        """切换置顶状态"""
        self.is_pinned = not self.is_pinned
        self.attributes('-topmost', self.is_pinned)
        pin_color = '#FF6B6B' if self.is_pinned else 'white'
        self.pin_btn.config(fg=pin_color)
        self.save_note()

    def on_return_pressed(self, event):
        """智能回车处理 - 自动编号列表 + 任务列表"""
        line_num = int(self.text.index(tk.INSERT).split('.')[0])
        line_start = f"{line_num}.0"
        line_end = f"{line_num}.end"
        line_text = self.text.get(line_start, line_end)

        state_marker, _, rest_text, indent = self._strip_status_label(line_text)

        ordered_match = re.match(r'^(\d+)\.\s+(.*)', rest_text)
        unordered_match = re.match(r'^([\-*])\s+(.*)', rest_text)

        if ordered_match:
            body = ordered_match.group(2)
            if body.strip():
                next_num = int(ordered_match.group(1)) + 1
                new_line = self._format_status_line(state_marker, indent, f'{next_num}. ')
                self.text.insert(tk.INSERT, f'\n{new_line}')
            else:
                self.text.delete(line_start, line_end)
                self.text.insert(line_start, f'{indent}☐ ')
            return 'break'

        if unordered_match:
            body = unordered_match.group(2)
            bullet = unordered_match.group(1)
            if body.strip():
                new_line = self._format_status_line(state_marker, indent, f'{bullet} ')
                self.text.insert(tk.INSERT, f'\n{new_line}')
            else:
                self.text.delete(line_start, line_end)
                self.text.insert(line_start, f'{indent}☐ ')
            return 'break'

        if state_marker:
            if rest_text:
                new_line = self._format_status_line(state_marker, indent, '')
                self.text.insert(tk.INSERT, f'\n{new_line}')
            else:
                self.text.insert(tk.INSERT, '\n☐ ')
            return 'break'

        self.text.insert(tk.INSERT, '\n☐ ')
        return 'break'

    def on_ctrl_enter(self, event):
        """Ctrl+Enter 快速切换当前行完成状态"""
        line_num = int(self.text.index(tk.INSERT).split('.')[0])
        line_text = self.text.get(f"{line_num}.0", f"{line_num}.end")
        state_marker, _, rest_text, indent = self._strip_status_label(line_text)

        if state_marker == '☑':
            self.change_status(line_num, '☐')
        elif state_marker:
            self.change_status(line_num, '☑')
        else:
            new_line = self._format_status_line('☑', indent, rest_text)
            self.text.delete(f"{line_num}.0", f"{line_num}.end")
            self.text.insert(f"{line_num}.0", new_line)
            self.change_status(line_num, '☑')
        return 'break'

    def on_tab_pressed(self, event):
        """Tab 键缩进当前行"""
        line_num = int(self.text.index(tk.INSERT).split('.')[0])
        sel = self.text.tag_ranges(tk.SEL)
        if sel:
            start_line = int(str(sel[0]).split('.')[0])
            end_line = int(str(sel[1]).split('.')[0])
            for ln in range(start_line, end_line + 1):
                self.text.insert(f"{ln}.0", "    ")
        else:
            self.text.insert(f"{line_num}.0", "    ")
        return 'break'

    def on_shift_tab_pressed(self, event):
        """Shift+Tab 取消缩进"""
        line_num = int(self.text.index(tk.INSERT).split('.')[0])
        sel = self.text.tag_ranges(tk.SEL)
        if sel:
            start_line = int(str(sel[0]).split('.')[0])
            end_line = int(str(sel[1]).split('.')[0])
            for ln in range(start_line, end_line + 1):
                line_text = self.text.get(f"{ln}.0", f"{ln}.0+4c")
                if line_text.startswith("    "):
                    self.text.delete(f"{ln}.0", f"{ln}.0+4c")
                elif line_text.startswith("\t"):
                    self.text.delete(f"{ln}.0", f"{ln}.0+1c")
                elif line_text.startswith("  "):
                    self.text.delete(f"{ln}.0", f"{ln}.0+2c")
                elif line_text.startswith(" "):
                    self.text.delete(f"{ln}.0", f"{ln}.0+1c")
        else:
            line_text = self.text.get(f"{line_num}.0", f"{line_num}.0+4c")
            if line_text.startswith("    "):
                self.text.delete(f"{line_num}.0", f"{line_num}.0+4c")
            elif line_text.startswith("\t"):
                self.text.delete(f"{line_num}.0", f"{line_num}.0+1c")
            elif line_text.startswith("  "):
                self.text.delete(f"{line_num}.0", f"{line_num}.0+2c")
            elif line_text.startswith(" "):
                self.text.delete(f"{line_num}.0", f"{line_num}.0+1c")
        return 'break'

    def on_paste_plain(self, event):
        """Ctrl+Shift+V 纯文本粘贴"""
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return 'break'
        self.text.insert(tk.INSERT, text)
        self._detect_urls()
        return 'break'

    def on_text_click(self, event):
        """处理文本点击"""
        index = self.text.index(f"@{event.x},{event.y}")
        line_num = index.split('.')[0]

        try:
            bbox = self.text.bbox(f"{line_num}.0")
            if not bbox:
                return

            line_content = self.text.get(f"{line_num}.0", f"{line_num}.end")
            if not line_content:
                return

            current_char = line_content[0]

            if (event.x <= bbox[0] + 20) and not self.text.tag_ranges(tk.SEL):
                if current_char not in STATUS_MARKERS:
                    self.text.delete(f"{line_num}.0", f"{line_num}.1")
                    self.text.insert(f"{line_num}.0", "☐")
                    current_char = "☐"

                self._show_status_menu(event, line_num, current_char)
                return 'break'
        except Exception as e:
            logger.error(f"处理点击事件出错: {e}")

    def _show_status_menu(self, event, line_num, current_char):
        """显示状态切换菜单"""
        status_menu = tk.Menu(self, tearoff=0, bg='white', fg='#333333')

        for marker, (tag_name, label, style) in STATUS_MARKERS.items():
            check = "✓ " if current_char == marker else ""
            status_menu.add_command(
                label=f"{check}{label} {marker}",
                command=lambda m=marker: self.change_status(line_num, m)
            )

        status_menu.add_separator()

        if line_num in self.line_reminders and self.line_reminders[line_num].get('active'):
            status_menu.add_command(
                label="取消提醒",
                command=lambda: self.cancel_line_reminder(line_num)
            )
        else:
            status_menu.add_command(
                label="设置行提醒",
                command=lambda: self.set_line_reminder(line_num)
            )

        status_menu.tk_popup(event.x_root, event.y_root)

    def change_status(self, line_num, new_marker):
        """更改行状态 - 高可见度状态标记"""
        try:
            old_line = self.text.get(f"{line_num}.0", f"{line_num}.end")
            old_marker, _, rest_text, indent = self._strip_status_label(old_line)
            new_line = self._format_status_line(new_marker, indent, rest_text)

            self.text.delete(f"{line_num}.0", f"{line_num}.end")
            self.text.insert(f"{line_num}.0", new_line)

            for _, _, old_tag in STATUS_MARKERS.values():
                self.text.tag_remove(old_tag, f"{line_num}.0", f"{line_num}.end")

            if new_marker in STATUS_MARKERS:
                _, _, status_tag = STATUS_MARKERS[new_marker]
                self.text.tag_add(status_tag, f"{line_num}.0", f"{line_num}.end")

            self.save_note()
        except Exception as e:
            logger.error(f"更改状态失败: {e}")

    def show_context_menu(self, event):
        """显示右键菜单"""
        self.menu.tk_popup(event.x_root, event.y_root)

    def on_key_release(self, event):
        """按键释放处理"""
        self.last_modified = datetime.now()
        self.time_label.config(text=self._get_time_str())
        self.status_label.config(text=self._get_status_str())
        self._detect_urls()
        self.save_note()

    def on_window_resize(self, event):
        """窗口大小改变处理"""
        if event.widget == self:
            self.current_height = event.height
            self.current_width = event.width

    # ============ 主题功能 ============

    def show_theme_menu(self, event=None):
        """显示主题选择菜单"""
        theme_menu = tk.Menu(self, tearoff=0, bg='white', fg='#333333')
        for color_id, color_info in NOTE_COLORS.items():
            theme_menu.add_command(
                label=f"● {color_info['name']}",
                foreground=color_info['header'],
                command=lambda c=color_id: self.apply_theme(c)
            )
        theme_menu.tk_popup(event.x_root, event.y_root)

    def apply_theme(self, color_id):
        """应用颜色主题"""
        if color_id not in NOTE_COLORS:
            return

        self.color_theme = color_id
        theme = NOTE_COLORS[color_id]

        self.bg_color = theme['paper']
        self.default_bg_color = self.bg_color
        self.header_bg = theme['header']
        self.text_color = theme['text']

        # 更新窗口
        self.configure(bg=self.header_bg)
        self.container.config(bg=self.bg_color)
        self.text.config(bg=self.bg_color, fg=self.text_color, insertbackground=self.text_color)

        self.resize_grip.config(fg=self.header_bg, bg=self.header_bg)

        self.header.config(bg=self.header_bg)
        for child in self.header.winfo_children():
            if isinstance(child, tk.Frame):
                child.config(bg=self.header_bg)
                for subchild in child.winfo_children():
                    subchild.config(bg=self.header_bg)
            else:
                child.config(bg=self.header_bg)
        # 更新标题和版本号颜色
        self.title_label.config(bg=self.header_bg)
        self.version_label.config(bg=self.header_bg)

        # 更新状态标签颜色
        self.status_label.config(bg=self.header_bg)

        # 更新底部
        self.bottom_bar.config(bg=self.header_bg)
        for child in self.bottom_bar.winfo_children():
            child.config(bg=self.header_bg)

        self.body_frame.config(bg=self.bg_color)
        self.main_frame.config(bg=self.bg_color)
        self._update_sidebar_colors()
        if hasattr(self, 'sidebar_toggle'):
            self.sidebar_toggle.config(bg=self.header_bg)

        if self.app:
            self.save_note()

    def choose_bg_color(self):
        """选择背景颜色"""
        color = colorchooser.askcolor(title="选择背景颜色", initialcolor=self.bg_color)
        if color[1]:
            self.bg_color = color[1]
            self.update_colors()
            if self.app:
                self.save_note()

    def update_colors(self):
        """更新所有UI元素颜色"""
        self.configure(bg=self.header_bg)
        self.container.config(bg=self.bg_color)
        self.text.config(bg=self.bg_color)
        self.resize_grip.config(fg=self.header_bg, bg=self.header_bg)
        self.body_frame.config(bg=self.bg_color)
        self.main_frame.config(bg=self.bg_color)
        if hasattr(self, 'sidebar_toggle'):
            self.sidebar_toggle.config(bg=self.header_bg)

    # ============ 格式功能 ============

    def change_font_size(self, delta):
        """改变字体大小"""
        try:
            current_font = self.text.cget('font')
            font_parts = current_font.split()
            size = int(font_parts[-1]) if font_parts[-1].isdigit() else 12
            new_size = max(8, min(24, size + delta))
            self.text.config(font=('Microsoft YaHei', new_size))
        except Exception as e:
            logger.error(f"改变字体大小失败: {e}")

    def change_text_color(self):
        """改变文字颜色"""
        color = colorchooser.askcolor(title="选择文字颜色")
        if color[1]:
            try:
                self.text.tag_add('custom_color', tk.SEL_FIRST, tk.SEL_LAST)
                self.text.tag_config('custom_color', foreground=color[1])
            except tk.TclError:
                pass

    def toggle_format(self, format_type):
        """切换文本格式"""
        try:
            sel_start = self.text.index(tk.SEL_FIRST)
            sel_end = self.text.index(tk.SEL_LAST)

            if format_type == 'bold':
                self.text.tag_add('bold', sel_start, sel_end)
                self.text.tag_config('bold', font=('Microsoft YaHei', 12, 'bold'))
            elif format_type == 'italic':
                self.text.tag_add('italic', sel_start, sel_end)
                self.text.tag_config('italic', font=('Microsoft YaHei', 12, 'italic'))
            elif format_type == 'underline':
                self.text.tag_add('underline', sel_start, sel_end)
                self.text.tag_config('underline', underline=True)
        except tk.TclError:
            pass

    # ============ 窗口设置 ============

    def show_transparency_dialog(self):
        """显示透明度设置对话框"""
        dialog = tk.Toplevel(self)
        dialog.title("调整透明度")
        dialog.geometry("300x120")
        dialog.resizable(False, False)
        dialog.transient(self)

        tk.Label(dialog, text="透明度:").pack(pady=10)

        scale = tk.Scale(dialog, from_=0.3, to=1.0, resolution=0.05,
                        orient=tk.HORIZONTAL, length=250)
        scale.set(self.current_alpha)
        scale.pack()

        def apply():
            self.current_alpha = scale.get()
            self.attributes('-alpha', self.current_alpha)
            dialog.destroy()
            self.save_note()

        tk.Button(dialog, text="确定", command=apply).pack(pady=10)

    def show_height_dialog(self):
        """显示高度设置对话框"""
        dialog = tk.Toplevel(self)
        dialog.title("调整高度")
        dialog.geometry("300x120")
        dialog.resizable(False, False)
        dialog.transient(self)

        tk.Label(dialog, text=f"高度 ({MIN_HEIGHT}-{MAX_HEIGHT}):").pack(pady=10)

        entry = tk.Entry(dialog)
        entry.insert(0, str(self.current_height))
        entry.pack()

        def apply():
            try:
                height = int(entry.get())
                height = max(MIN_HEIGHT, min(MAX_HEIGHT, height))
                self.current_height = height
                self.geometry(f'{self.current_width}x{height}')
                dialog.destroy()
                self.save_note()
            except ValueError:
                pass

        tk.Button(dialog, text="确定", command=apply).pack(pady=10)

    # ============ 文件操作 ============

    def add_file(self, event=None):
        """添加文件附件"""
        file_path = filedialog.askopenfilename(title="选择文件")
        if file_path:
            self.attached_files.append(file_path)
            insert_pos = self.text.index(tk.INSERT)
            file_name = os.path.basename(file_path)
            tag_name = f"file_{len(self._file_map)}"
            self._file_map[tag_name] = file_path
            self.text.insert(insert_pos, f"📎 {file_name} ")
            start_idx = f"{insert_pos} + 1c"
            end_idx = f"{insert_pos} + {1 + len(file_name)}c"
            self.text.tag_add(tag_name, start_idx, end_idx)
            self.text.tag_bind(tag_name, '<Button-1>', self._on_file_click)
            self.text.tag_bind(tag_name, '<Enter>', self._on_url_enter)
            self.text.tag_bind(tag_name, '<Leave>', self._on_url_leave)
            self.save_note()

    def insert_image(self, event=None):
        """插入图片"""
        file_path = filedialog.askopenfilename(
            title="选择图片",
            filetypes=[("图片文件", "*.png;*.jpg;*.jpeg;*.gif")]
        )

        if file_path:
            try:
                insert_pos = self.text.index(tk.INSERT)
                image = Image.open(file_path)
                image.thumbnail((200, 200))
                photo = ImageTk.PhotoImage(image)

                self.text.image_create(insert_pos, image=photo)
                self.text.insert(insert_pos + " +1c", " ")

                if not hasattr(self, 'images'):
                    self.images = []
                self.images.append(photo)
                self.save_note()
            except Exception as e:
                messagebox.showerror("错误", f"插入图片失败: {e}")

    def export_note(self, event=None):
        """导出便签"""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")]
        )
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(self.text.get('1.0', tk.END))
                messagebox.showinfo("成功", "便签已导出")
            except Exception as e:
                messagebox.showerror("错误", f"导出失败: {e}")

    def delete_current_line(self):
        """删除当前行"""
        try:
            current_line = self.text.index(tk.INSERT).split('.')[0]
            self.text.delete(f"{current_line}.0", f"{int(current_line) + 1}.0")
            self.save_note()
        except Exception as e:
            logger.error(f"删除行失败: {e}")

    # ============ 提醒功能 ============

    def set_reminder(self):
        """设置提醒"""
        dialog = tk.Toplevel(self)
        dialog.title("设置提醒")
        dialog.geometry("350x300")
        dialog.transient(self)

        tk.Label(dialog, text="提醒时间:").pack(pady=5)

        time_frame = tk.Frame(dialog)
        time_frame.pack(pady=5)

        hour_var = tk.StringVar(value="09")
        minute_var = tk.StringVar(value="00")

        tk.Spinbox(time_frame, from_=0, to=23, width=3, textvariable=hour_var).pack(side=tk.LEFT)
        tk.Label(time_frame, text=":").pack(side=tk.LEFT)
        tk.Spinbox(time_frame, from_=0, to=59, width=3, textvariable=minute_var).pack(side=tk.LEFT)

        tk.Label(dialog, text="提醒内容:").pack(pady=5)
        content_entry = tk.Entry(dialog, width=30)
        content_entry.pack(pady=5)
        content_entry.insert(0, "便签提醒")

        tk.Label(dialog, text="重复:").pack(pady=5)
        repeat_var = tk.StringVar(value='none')
        repeat_menu = ttk.Combobox(dialog, textvariable=repeat_var,
                                   values=list(REPEAT_INTERVALS.keys()), state='readonly')
        repeat_menu.pack(pady=5)

        def confirm():
            try:
                hour = int(hour_var.get())
                minute = int(minute_var.get())
                reminder_time = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)

                if reminder_time < datetime.now():
                    reminder_time += timedelta(days=1)

                self.reminders.append({
                    'time': reminder_time,
                    'content': content_entry.get(),
                    'active': True,
                    'repeat_interval': repeat_var.get()
                })

                self.save_note()
                dialog.destroy()
                messagebox.showinfo("成功", "提醒设置成功")
            except Exception as e:
                messagebox.showerror("错误", f"设置失败: {e}")

        tk.Button(dialog, text="确认", command=confirm).pack(pady=10)

    def set_line_reminder(self, line_num):
        """设置行提醒"""
        dialog = tk.Toplevel(self)
        dialog.title(f"设置行 {line_num} 提醒")
        dialog.geometry("300x200")
        dialog.transient(self)

        tk.Label(dialog, text="提醒时间:").pack(pady=5)

        time_frame = tk.Frame(dialog)
        time_frame.pack(pady=5)

        hour_var = tk.StringVar(value="09")
        minute_var = tk.StringVar(value="00")

        tk.Spinbox(time_frame, from_=0, to=23, width=3, textvariable=hour_var).pack(side=tk.LEFT)
        tk.Label(time_frame, text=":").pack(side=tk.LEFT)
        tk.Spinbox(time_frame, from_=0, to=59, width=3, textvariable=minute_var).pack(side=tk.LEFT)

        def confirm():
            try:
                hour = int(hour_var.get())
                minute = int(minute_var.get())
                reminder_time = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)

                if reminder_time < datetime.now():
                    reminder_time += timedelta(days=1)

                self.line_reminders[line_num] = {
                    'time': reminder_time,
                    'active': True
                }

                self.save_note()
                dialog.destroy()
            except Exception as e:
                messagebox.showerror("错误", f"设置失败: {e}")

        tk.Button(dialog, text="确认", command=confirm).pack(pady=10)

    def cancel_line_reminder(self, line_num):
        """取消行提醒"""
        if line_num in self.line_reminders:
            self.line_reminders[line_num]['active'] = False
            self.save_note()

    def manage_reminders(self):
        """管理所有提醒"""
        dialog = tk.Toplevel(self)
        dialog.title("管理提醒")
        dialog.geometry("400x300")
        dialog.transient(self)

        listbox = tk.Listbox(dialog, width=50, height=10)
        listbox.pack(pady=10, padx=10, fill=tk.BOTH, expand=True)

        for i, reminder in enumerate(self.reminders):
            if reminder.get('active'):
                time_str = reminder['time'].strftime('%Y-%m-%d %H:%M')
                listbox.insert(tk.END, f"{i+1}. {time_str} - {reminder.get('content', '')}")

        def delete_selected():
            selection = listbox.curselection()
            if selection:
                idx = selection[0]
                if idx < len(self.reminders):
                    self.reminders[idx]['active'] = False
                    listbox.delete(idx)
                    self.save_note()

        tk.Button(dialog, text="删除选中", command=delete_selected).pack(pady=5)
        tk.Button(dialog, text="关闭", command=dialog.destroy).pack(pady=5)

    def show_reminder(self):
        """显示提醒"""
        self.deiconify()
        self.attributes('-topmost', True)
        self.after(1000, lambda: self.attributes('-topmost', self.is_pinned))
        messagebox.showinfo("提醒", "您有一条便签提醒！")

    # ============ 赞助功能 ============

    def open_sponsor_window(self):
        """打开赞助窗口"""
        sponsor_window = tk.Toplevel(self)
        sponsor_window.title("赞助作者")
        sponsor_window.geometry("400x500")
        sponsor_window.transient(self)
        sponsor_window.resizable(False, False)

        tk.Label(sponsor_window, text="如果这个小工具对您有帮助，\n欢迎打赏支持开发者继续维护",
                font=('Microsoft YaHei', 11)).pack(pady=10)

        try:
            from src.config.settings import QR_CODE_PATH
            if QR_CODE_PATH.exists():
                img = Image.open(QR_CODE_PATH)
                img = img.resize((250, 250), Image.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                label = tk.Label(sponsor_window, image=photo)
                label.image = photo
                label.pack(pady=20)
        except Exception as e:
            logger.error(f"加载二维码失败: {e}")

        tk.Label(sponsor_window, text="微信/支付宝扫码赞助", font=('Microsoft YaHei', 10)).pack(pady=10)

    # ============ 链接识别 ============

    URL_PATTERN = re.compile(r'https?://[^\s<>"{}|\\^`\[\]]+')

    _url_detect_timer = None

    def _detect_urls(self):
        """检测文本中的URL并添加点击标记（防抖）"""
        if self._url_detect_timer:
            self.after_cancel(self._url_detect_timer)
        self._url_detect_timer = self.after(300, self._do_detect_urls)

    def _do_detect_urls(self):
        """实际执行URL检测"""
        content = self.text.get('1.0', 'end-1c')
        self.text.tag_remove('url', '1.0', 'end')

        for match in self.URL_PATTERN.finditer(content):
            start = match.start()
            end = match.end()
            start_idx = f"1.0+{start}c"
            end_idx = f"1.0+{end}c"
            self.text.tag_add('url', start_idx, end_idx)

    def _detect_urls_on_load(self):
        """加载时一次性检测URL"""
        self.after(100, self._detect_urls)

    def _restore_file_tags(self):
        """加载后恢复文件附件的标签和点击绑定"""
        self.after(200, self._do_restore_file_tags)

    def _do_restore_file_tags(self):
        content = self.text.get('1.0', 'end-1c')
        for tag_name, file_path in list(self._file_map.items()):
            file_name = os.path.basename(file_path)
            search_start = '1.0'
            while True:
                pos = self.text.search(f"📎 {file_name}", search_start, 'end', nocase=True)
                if not pos:
                    break
                start_idx = f"{pos} + 1c"
                end_idx = f"{pos} + {1 + len(file_name)}c"
                self.text.tag_add(tag_name, start_idx, end_idx)
                self.text.tag_bind(tag_name, '<Button-1>', self._on_file_click)
                self.text.tag_bind(tag_name, '<Enter>', self._on_url_enter)
                self.text.tag_bind(tag_name, '<Leave>', self._on_url_leave)
                self.text.tag_config(tag_name, foreground='#1976D2', underline=True)
                search_start = f"{pos} + 1c"

    def _mark_status_lines(self):
        """加载后标记所有行的状态文字，旧数据自动补标签"""
        total_lines = int(self.text.index('end-1c').split('.')[0])
        for ln in range(1, total_lines + 1):
            line_text = self.text.get(f"{ln}.0", f"{ln}.end")
            old_marker, old_label, rest_text, indent = self._strip_status_label(line_text)
            if old_marker and old_marker != '☐' and not old_label:
                new_line = self._format_status_line(old_marker, indent, rest_text)
                self.text.delete(f"{ln}.0", f"{ln}.end")
                self.text.insert(f"{ln}.0", new_line)
            if old_marker and old_marker in STATUS_MARKERS:
                _, _, status_tag = STATUS_MARKERS[old_marker]
                self.text.tag_add(status_tag, f"{ln}.0", f"{ln}.end")

    def _on_url_click(self, event):
        """点击URL打开浏览器"""
        index = self.text.index(f"@{event.x},{event.y}")
        for tag_name in self.text.tag_names(index):
            if tag_name == 'url':
                ranges = self.text.tag_ranges('url')
                for i in range(0, len(ranges), 2):
                    if self.text.compare(index, '>=', ranges[i]) and \
                       self.text.compare(index, '<=', ranges[i + 1]):
                        url = self.text.get(ranges[i], ranges[i + 1])
                        open_url(url)
                        return

    def _on_file_click(self, event):
        """点击文件附件打开文件"""
        index = self.text.index(f"@{event.x},{event.y}")
        for tag_name in self.text.tag_names(index):
            if tag_name in self._file_map:
                file_path = self._file_map[tag_name]
                if os.path.exists(file_path):
                    os.startfile(file_path)
                else:
                    messagebox.showwarning("文件不存在", f"文件已被移动或删除:\n{file_path}")
                return

    def _on_url_enter(self, event):
        """鼠标悬停URL时改变光标"""
        self.text.config(cursor='hand2')

    def _on_url_leave(self, event):
        """鼠标离开URL时恢复光标"""
        self.text.config(cursor='xterm')

    # ============ 保存和删除 ============

    def save_note(self):
        """保存便签"""
        if self.app:
            self.app.save_note(self)

    def quit_app(self, event=None):
        """退出应用"""
        if self.app:
            self.app.quit_app()
        else:
            self.destroy()

    def close_note(self):
        """关闭便签窗口 - 直接隐藏"""
        self.save_note()
        if self.winfo_exists():
            self.withdraw()

    def confirm_delete(self):
        """确认删除便签"""
        if messagebox.askyesno("确认删除", "确定要删除这个便签吗？"):
            if self.app:
                self.app.delete_note(self)
            self.destroy()
