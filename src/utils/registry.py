"""
注册表管理模块 - 处理Windows注册表操作

遵循单一职责原则，封装注册表相关操作
"""
import sys
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class RegistryManager:
    """
    Windows注册表管理器
    
    提供注册状态检查、保存等功能，自动处理跨平台兼容性
    """
    
    REG_PATH = r"Software\StickyNotes"
    RUN_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
    RUN_KEY = "StickyNotes"
    
    def __init__(self):
        self._winreg = None
        if sys.platform == 'win32':
            try:
                import winreg
                self._winreg = winreg
            except ImportError:
                logger.warning("winreg模块不可用")
    
    def is_available(self) -> bool:
        """检查注册表功能是否可用"""
        return self._winreg is not None
    
    def check_registration(self) -> tuple:
        """
        检查注册状态
        
        Returns:
            tuple: (registered: bool, first_run_date: datetime)
        """
        if not self.is_available():
            return False, datetime.now()
        
        try:
            key = self._winreg.OpenKey(
                self._winreg.HKEY_CURRENT_USER,
                self.REG_PATH,
                0,
                self._winreg.KEY_READ
            )
            try:
                reg_value, _ = self._winreg.QueryValueEx(key, "Registered")
                registered = reg_value == "True"
                
                first_run_str, _ = self._winreg.QueryValueEx(key, "FirstRun")
                first_run_date = datetime.strptime(first_run_str, "%Y-%m-%d")
            except FileNotFoundError:
                registered = False
                first_run_date = datetime.now()
                self.save_registration(registered, first_run_date)
            finally:
                key.Close()
            
            return registered, first_run_date
        except Exception as e:
            logger.error(f"检查注册状态失败: {e}")
            return False, datetime.now()
    
    def save_registration(self, registered: bool, first_run_date: datetime) -> bool:
        """
        保存注册信息
        
        Args:
            registered: 是否已注册
            first_run_date: 首次运行日期
            
        Returns:
            bool: 是否保存成功
        """
        if not self.is_available():
            return False
        
        try:
            key = self._winreg.CreateKey(
                self._winreg.HKEY_CURRENT_USER,
                self.REG_PATH
            )
            self._winreg.SetValueEx(
                key, "Registered", 0, self._winreg.REG_SZ, str(registered)
            )
            self._winreg.SetValueEx(
                key, "FirstRun", 0, self._winreg.REG_SZ, 
                first_run_date.strftime("%Y-%m-%d")
            )
            self._winreg.CloseKey(key)
            return True
        except Exception as e:
            logger.error(f"保存注册信息失败: {e}")
            try:
                self._winreg.CreateKey(self._winreg.HKEY_CURRENT_USER, r"Software")
                key = self._winreg.CreateKey(
                    self._winreg.HKEY_CURRENT_USER,
                    self.REG_PATH
                )
                self._winreg.SetValueEx(
                    key, "Registered", 0, self._winreg.REG_SZ, str(registered)
                )
                self._winreg.SetValueEx(
                    key, "FirstRun", 0, self._winreg.REG_SZ,
                    first_run_date.strftime("%Y-%m-%d")
                )
                self._winreg.CloseKey(key)
                return True
            except Exception as e2:
                logger.error(f"创建注册表键失败: {e2}")
                return False
    
    def check_auto_start(self) -> bool:
        """
        检查是否设置了开机自启动
        
        Returns:
            bool: 是否已设置开机自启动
        """
        if not self.is_available():
            return False
        
        try:
            key = self._winreg.OpenKey(
                self._winreg.HKEY_CURRENT_USER,
                self.RUN_PATH,
                0,
                self._winreg.KEY_READ
            )
            try:
                self._winreg.QueryValueEx(key, self.RUN_KEY)
                return True
            except FileNotFoundError:
                return False
            finally:
                key.Close()
        except Exception as e:
            logger.error(f"检查开机启动失败: {e}")
            return False
    
    def set_auto_start(self, enable: bool = True) -> bool:
        """
        设置或取消开机自启动
        
        Args:
            enable: 是否启用开机自启动
            
        Returns:
            bool: 是否操作成功
        """
        if not self.is_available():
            return False
        
        try:
            import sys
            key = self._winreg.OpenKey(
                self._winreg.HKEY_CURRENT_USER,
                self.RUN_PATH,
                0,
                self._winreg.KEY_SET_VALUE
            )
            
            if enable:
                if getattr(sys, 'frozen', False):
                    exe_path = sys.executable
                else:
                    exe_path = sys.argv[0]
                    if not exe_path.endswith('.exe'):
                        from tkinter import messagebox
                        messagebox.showwarning(
                            "提示",
                            "请将程序打包为exe后再设置开机自启动"
                        )
                        return False
                
                self._winreg.SetValueEx(
                    key, self.RUN_KEY, 0, self._winreg.REG_SZ, exe_path
                )
            else:
                try:
                    self._winreg.DeleteValue(key, self.RUN_KEY)
                except FileNotFoundError:
                    pass
            
            key.Close()
            return True
        except Exception as e:
            logger.error(f"设置开机启动失败: {e}")
            return False