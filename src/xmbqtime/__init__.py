"""
主应用类 - StickyNotesApp

遵循单一职责原则，作为应用的核心控制器
"""
import tkinter as tk
from tkinter import messagebox
import pystray
from PIL import Image, ImageDraw, ImageFont
import threading
import logging
from datetime import datetime
import os
import sys

from src.config.settings import VERSION, UPDATE_URL, DOWNLOAD_URL, BASE_PATH, ICON_PATH, MIN_HEIGHT, MAX_HEIGHT, DEFAULT_COLOR, DEFAULT_SHORTCUTS
from src.utils.helpers import open_url, parse_datetime
from src.utils.registry import RegistryManager
from src.storage.note_storage import NoteStorage
from src.ui.sticky_note import StickyNote

logger = logging.getLogger(__name__)


class StickyNotesApp:
    """
    便签应用主类

    负责应用的初始化、便签管理、托盘图标、更新检查等核心功能
    """

    MAX_NOTES = 50

    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()

        self.notes = []

        self.registry = RegistryManager()
        self.storage = NoteStorage()

        self.update_url = UPDATE_URL
        self.download_url = DOWNLOAD_URL
        
        self.shortcuts = [dict(s) for s in DEFAULT_SHORTCUTS]
        self.ai_history = []

        self._create_tray_icon()
        self._setup_auto_save()
        self._load_notes()
        self._check_auto_start()

        threading.Thread(target=self.check_for_updates, args=(True,), daemon=True).start()

    def _create_tray_icon(self):
        """创建系统托盘图标"""
        try:
            icon_path = ICON_PATH

            if icon_path.exists():
                image = Image.open(icon_path)
                image = image.resize((64, 64), Image.LANCZOS)
            else:
                image = Image.new('RGBA', (64, 64), (255, 255, 255, 0))
                dc = ImageDraw.Draw(image)
                font = ImageFont.load_default()
                dc.text((10, 10), '📝', font=font, fill=(255, 215, 0, 255))

            menu_items = [
                pystray.MenuItem('新建便签', lambda: self.root.after(0, self.create_note)),
                pystray.MenuItem('隐藏便签', lambda: self.root.after(0, self.hide_all_notes)),
                pystray.MenuItem('显示便签', lambda: self.root.after(0, self.show_all_notes), default=True),
                pystray.MenuItem(
                    '开机自启动',
                    lambda: self.root.after(0, self.toggle_auto_start),
                    checked=lambda item: self.registry.check_auto_start()
                ),
                pystray.MenuItem('检查更新', lambda: self.root.after(0, self.check_for_updates)),
                # pystray.MenuItem('赞助作者', lambda: self.root.after(0, self._show_sponsor)),
                pystray.MenuItem('退出', lambda: self.root.after(0, self.quit_app))
            ]

            self.icon = pystray.Icon('sticky_notes', image, '便签管理', menu_items)
            self.tray_thread = threading.Thread(target=self.icon.run)
            self.tray_thread.daemon = True
            self.tray_thread.start()

        except Exception as e:
            logger.error(f"创建托盘图标失败: {e}")

    def _show_sponsor(self):
        """显示赞助窗口"""
        if self.notes and self.notes[0].winfo_exists():
            self.notes[0].open_sponsor_window()
        else:
            note = self.create_note()
            if note:
                note.open_sponsor_window()

    def _setup_auto_save(self):
        """设置自动保存"""
        def save_task():
            try:
                for note in self.notes:
                    if isinstance(note, StickyNote) and note.winfo_exists():
                        try:
                            self.save_note(note, batch_mode=True)
                        except Exception as e:
                            logger.error(f"自动保存便签失败: {e}")
            except Exception as e:
                logger.error(f"自动保存任务出错: {e}")
            finally:
                self.root.after(30000, save_task)

        self.root.after(10000, save_task)

    def _load_notes(self):
        """加载便签"""
        try:
            notes_data = self.storage.load_notes()
            for note_data in notes_data:
                note = self.create_note(
                    x=note_data.get('x'),
                    y=note_data.get('y'),
                    is_loading=True
                )
                note.note_id = note_data['id']
                note.create_time = parse_datetime(note_data['create_time'])
                note.last_modified = parse_datetime(note_data['last_modified'])
                note.default_bg_color = note_data.get('bg_color', note.default_bg_color)
                note.bg_color = note.default_bg_color
                note.color_theme = note_data.get('color_theme', DEFAULT_COLOR)
                note.is_pinned = note_data.get('is_pinned', False)
                note.attributes('-topmost', note.is_pinned)
                pin_color = '#FF6B6B' if note.is_pinned else 'white'
                note.pin_btn.config(fg=pin_color)
                note.current_alpha = note_data.get('current_alpha', note.current_alpha)
                note.attached_files = note_data.get('attached_files', [])
                note._file_map = note_data.get('_file_map', {})

                if 'height' in note_data:
                    height = max(MIN_HEIGHT, min(MAX_HEIGHT, note_data['height']))
                    note.current_height = height
                    note.geometry(f'{note.current_width}x{height}')

                note.attributes('-alpha', note.current_alpha)
                note.text.insert("1.0", note_data['content'])
                
                # 应用保存的颜色主题
                if 'color_theme' in note_data:
                    note.apply_theme(note_data['color_theme'])
                else:
                    note.update_colors()

                # 恢复侧边栏状态
                note.sidebar_visible = note_data.get('sidebar_visible', True)
                if not note.sidebar_visible and hasattr(note, 'sidebar') and note.sidebar.winfo_exists():
                    note.sidebar.pack_forget()
                    note.sidebar_toggle.config(text='☰')

                # 加载后检测URL和状态标记
                note._detect_urls_on_load()
                note._mark_status_lines()
                note._restore_file_tags()

        except Exception as e:
            logger.error(f"加载便签失败: {e}")

    def _check_auto_start(self):
        """检查开机自启动状态"""
        pass

    def create_note(self, x=None, y=None, is_loading=False):
        """创建新便签"""
        if len(self.notes) >= self.MAX_NOTES:
            messagebox.showwarning("警告", f"最多只能创建{self.MAX_NOTES}个便签")
            return None

        note = StickyNote(self, x, y)
        self.notes.append(note)

        if not is_loading:
            self.save_note(note)

        return note

    def save_note(self, note, batch_mode=False):
        """保存便签"""
        try:
            if not hasattr(note, 'text') or not note.winfo_exists():
                return False

            note_id = getattr(note, 'note_id', None) or len(self.notes) + 1
            note.note_id = note_id

            note_data = {
                'id': note_id,
                'x': note.winfo_x(),
                'y': note.winfo_y(),
                'width': note.winfo_width(),
                'height': note.current_height,
                'content': note.text.get('1.0', 'end-1c'),
                'bg_color': note.default_bg_color,
                'color_theme': getattr(note, 'color_theme', DEFAULT_COLOR),
                'current_alpha': note.current_alpha,
                'is_pinned': note.is_pinned,
                'is_completed': note.is_completed,
                'sidebar_visible': getattr(note, 'sidebar_visible', True),
                'create_time': note.create_time.isoformat(),
                'last_modified': datetime.now().isoformat(),
                'attached_files': getattr(note, 'attached_files', []),
                '_file_map': getattr(note, '_file_map', {}),
                'reminders': [
                    {
                        'time': r['time'].isoformat() if r['time'] else None,
                        'content': r.get('content', ''),
                        'active': r.get('active', False),
                        'repeat_interval': r.get('repeat_interval', 'none')
                    } for r in getattr(note, 'reminders', [])
                ]
            }

            success = self.storage.save_note(note_data, batch_mode)
            if success:
                note.note_id = note_data['id']

            return success
        except Exception as e:
            if not batch_mode:
                logger.error(f"保存便签失败: {e}")
            return False

    def delete_note(self, note):
        """删除便签"""
        try:
            if note.note_id:
                self.storage.delete_note(note.note_id)
            # 从列表中移除已删除的便签
            if note in self.notes:
                self.notes.remove(note)
        except Exception as e:
            logger.error(f"删除便签失败: {e}")

    def hide_all_notes(self):
        """隐藏所有便签"""
        for note in self.notes[:]:
            if note.winfo_exists():
                note.withdraw()

    def show_all_notes(self):
        """显示所有便签"""
        for note in self.notes[:]:
            if note.winfo_exists():
                note.deiconify()

    def toggle_auto_start(self):
        """切换开机自启动"""
        if self.registry.check_auto_start():
            self.registry.set_auto_start(False)
            messagebox.showinfo("提示", "已取消开机自启动")
        else:
            if self.registry.set_auto_start(True):
                messagebox.showinfo("提示", "已设置开机自启动")

    def schedule_reminder_check(self):
        """安排提醒检查"""
        self.root.after(60000, self.check_reminders)

    def check_reminders(self):
        """检查所有提醒"""
        now = datetime.now()
        for note in self.notes:
            if hasattr(note, 'reminders'):
                for reminder in note.reminders:
                    if reminder.get('active') and reminder.get('time'):
                        reminder_time = parse_datetime(reminder['time'])
                        if reminder_time <= now:
                            note.show_reminder()

            if hasattr(note, 'line_reminders'):
                for line_num, reminder in note.line_reminders.items():
                    if reminder.get('active') and reminder['time'] <= now:
                        note.show_reminder()

        self.schedule_reminder_check()

    def check_for_updates(self, silent=False):
        """检查更新"""
        try:
            import requests
            from packaging import version

            response = requests.get(self.update_url, timeout=10)
            response.raise_for_status()
            update_info = response.json()

            latest_version = update_info.get('version')
            if not latest_version:
                if not silent:
                    self.root.after(0, lambda: messagebox.showinfo("检查更新", "未获取到版本信息"))
                return (False, None, None)

            changelog = update_info.get('changelog', '')
            download_url = update_info.get('download_url', self.download_url)

            if version.parse(latest_version) > version.parse(VERSION):
                if not silent:
                    self.root.after(0, lambda: self.show_update_dialog(latest_version, changelog, download_url))
                return (True, latest_version, changelog)
            else:
                if not silent:
                    self.root.after(0, lambda: messagebox.showinfo("检查更新", "当前已是最新版本"))
                return (False, None, None)

        except Exception as e:
            logger.error(f"检查更新失败: {e}")
            if not silent:
                self.root.after(0, lambda err=e: messagebox.showerror("检查更新", f"检查更新失败: {err}"))
            return (False, None, None)

    def show_update_dialog(self, new_version, changelog, download_url):
        """显示更新对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title(f"发现新版本 {new_version}")
        dialog.geometry("500x400")

        tk.Label(dialog, text=f"当前版本: {VERSION}\n新版本: {new_version}").pack(pady=5)
        tk.Label(dialog, text="更新内容:").pack()
        changelog_text = tk.Text(dialog, height=10, wrap=tk.WORD)
        changelog_text.insert(tk.END, changelog)
        changelog_text.config(state=tk.DISABLED)
        changelog_text.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)

        btn_frame = tk.Frame(dialog)
        btn_frame.pack(pady=10)

        tk.Button(btn_frame, text="立即更新",
                  command=lambda: [self.download_update(download_url), dialog.destroy()]).pack(side=tk.LEFT, padx=10)
        tk.Button(btn_frame, text="稍后提醒", command=dialog.destroy).pack(side=tk.LEFT, padx=10)

    def download_update(self, download_url):
        """下载更新"""
        try:
            import requests
            from urllib.parse import urlparse
            import tempfile

            temp_dir = tempfile.mkdtemp()
            filename = os.path.basename(urlparse(download_url).path)
            temp_path = os.path.join(temp_dir, filename)

            progress = tk.Toplevel(self.root)
            progress.title("下载更新")
            progress.geometry("400x150")
            progress.transient(self.root)

            tk.Label(progress, text="正在下载更新...").pack(pady=10)
            progress_var = tk.DoubleVar()
            progress_bar = tk.ttk.Progressbar(progress, variable=progress_var, maximum=100)
            progress_bar.pack(pady=10, padx=20, fill=tk.X)
            status_label = tk.Label(progress, text="准备下载...")
            status_label.pack()

            def update_ui(percent, text):
                self.root.after(0, lambda: (progress_var.set(percent), status_label.config(text=text)))

            def download():
                try:
                    response = requests.get(download_url, stream=True, timeout=30)
                    response.raise_for_status()
                    total_size = int(response.headers.get('content-length', 0))
                    downloaded = 0

                    with open(temp_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                                downloaded += len(chunk)
                                if total_size > 0:
                                    percent = (downloaded / total_size) * 100
                                    update_ui(percent, f"下载中: {percent:.1f}%")

                    update_ui(100, "下载完成，准备安装...")
                    self.root.after(0, lambda: self._finish_download(temp_path, progress))
                except Exception as e:
                    update_ui(0, f"下载失败: {str(e)}")

            threading.Thread(target=download, daemon=True).start()
        except Exception as e:
            messagebox.showerror("更新错误", f"下载更新失败: {str(e)}")

    def _finish_download(self, temp_path, progress_window):
        """下载完成后处理（主线程）"""
        progress_window.destroy()
        self.install_update(temp_path)

    def install_update(self, update_path):
        """安装更新"""
        try:
            import shutil
            import tempfile

            if update_path.endswith('.exe'):
                os.startfile(update_path)
                messagebox.showinfo("更新", "更新程序已启动，请按照提示完成更新")
                self.quit_app()
                return

            temp_dir = tempfile.mkdtemp()

            if update_path.endswith('.zip'):
                import zipfile
                with zipfile.ZipFile(update_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
            else:
                raise ValueError("不支持的更新文件格式")

            app_dir = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else BASE_PATH

            for root_dir, dirs, files in os.walk(temp_dir):
                for file in files:
                    src = os.path.join(root_dir, file)
                    dst = os.path.join(app_dir, os.path.relpath(src, temp_dir))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    if os.path.basename(dst) != 'notes.json':
                        shutil.copy2(src, dst)

            messagebox.showinfo("更新", "更新已成功安装，请重启应用")
            self.quit_app()
        except Exception as e:
            messagebox.showerror("更新错误", f"安装更新失败: {str(e)}")

    def run(self):
        """运行应用"""
        try:
            self.schedule_reminder_check()
            self.root.mainloop()
        except Exception as e:
            logger.error(f"程序运行出错: {e}")
        finally:
            self.cleanup()

    def cleanup(self):
        """清理资源"""
        try:
            for note in self.notes:
                try:
                    note.destroy()
                except Exception:
                    pass
            self.notes.clear()
        except Exception as e:
            logger.error(f"清理资源时出错: {e}")

    def quit_app(self):
        """退出应用"""
        try:
            for note in self.notes:
                if note.winfo_exists():
                    self.save_note(note)

            if hasattr(self, 'icon'):
                self.icon.stop()

            if hasattr(self, 'tray_thread') and self.tray_thread.is_alive():
                self.tray_thread.join(timeout=2.0)

            for note in self.notes[:]:
                try:
                    note.destroy()
                except Exception:
                    pass

            self.root.quit()
            self.root.destroy()
        except Exception as e:
            logger.error(f"退出过程中发生错误: {e}")
        finally:
            sys.exit(0)