"""
工具函数模块 - 通用工具函数集合

遵循单一职责原则，提供通用的工具功能
"""
import hashlib
import uuid
import platform
import subprocess
import webbrowser
import json
import os
import sys
from typing import Any, Dict, List, Optional


def generate_machine_code() -> str:
    """
    生成基于硬件信息的机器码
    
    Returns:
        str: 16位大写机器码
    """
    try:
        info = {
            'machine': platform.machine(),
            'node': platform.node(),
            'processor': platform.processor(),
            'system': platform.system(),
            'mac': ':'.join([
                '{:02x}'.format((uuid.getnode() >> ele) & 0xff)
                for ele in range(0, 8 * 6, 8)
            ][::-1])
        }
        hash_obj = hashlib.sha256(str(info).encode())
        return hash_obj.hexdigest()[:16].upper()
    except Exception:
        return str(uuid.uuid4()).replace('-', '')[:16].upper()


def validate_license_code(machine_code: str, license_code: str) -> bool:
    """
    验证注册码是否有效
    
    Args:
        machine_code: 机器码
        license_code: 用户输入的注册码
        
    Returns:
        bool: 注册码是否有效
    """
    try:
        salt = "xiaomu_vip_2023"
        hash1 = hashlib.sha256((machine_code + salt).encode()).hexdigest()
        hash2 = hashlib.md5((hash1 + salt[::-1]).encode()).hexdigest()
        expected_code = '-'.join([hash2[i:i+4] for i in range(0, 16, 4)]).upper()
        return license_code.strip().upper() == expected_code
    except Exception:
        return False


def clean_text(text: str) -> str:
    """
    清理文本，处理无法编码的字符
    
    Args:
        text: 原始文本
        
    Returns:
        str: 清理后的文本
    """
    if not isinstance(text, str):
        return text
    
    try:
        text.encode('utf-8')
        return text
    except UnicodeEncodeError:
        cleaned = []
        for char in text:
            try:
                char.encode('utf-8')
                cleaned.append(char)
            except UnicodeEncodeError:
                cleaned.append('�')
        return ''.join(cleaned)


def clean_data(data: Any) -> Any:
    """
    递归清理数据中的所有字符串
    
    Args:
        data: 原始数据
        
    Returns:
        Any: 清理后的数据
    """
    if isinstance(data, dict):
        return {k: clean_data(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [clean_data(item) for item in data]
    elif isinstance(data, str):
        return clean_text(data)
    return data


def atomic_write_json(file_path: str, data: List[Dict]) -> bool:
    """
    原子方式写入JSON文件，确保数据完整性
    
    Args:
        file_path: 文件路径
        data: 要写入的数据
        
    Returns:
        bool: 写入是否成功
    """
    temp_path = file_path + '.tmp'
    try:
        with open(temp_path, 'w', encoding='utf-8', errors='replace') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, file_path)
        return True
    except Exception:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
        return False


def open_file_directory(file_path: str) -> bool:
    """
    打开文件所在目录
    
    Args:
        file_path: 文件路径
        
    Returns:
        bool: 操作是否成功
    """
    try:
        if not os.path.exists(file_path):
            return False
        
        directory = os.path.dirname(os.path.abspath(file_path))
        
        if sys.platform == 'win32':
            subprocess.Popen(
                f'explorer /select, "{os.path.normpath(file_path)}"',
                shell=True
            )
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', directory])
        else:
            subprocess.Popen(['xdg-open', directory])
        return True
    except Exception:
        return False


def open_url(url: str) -> None:
    """
    在浏览器中打开URL
    
    Args:
        url: 要打开的URL
    """
    webbrowser.open_new(url)


def format_time(dt) -> str:
    """
    格式化时间显示
    
    Args:
        dt: datetime对象
        
    Returns:
        str: 格式化的时间字符串
    """
    return dt.strftime('%m-%d %H:%M')


def format_datetime(dt) -> str:
    """
    格式化日期时间显示
    
    Args:
        dt: datetime对象
        
    Returns:
        str: 格式化的日期时间字符串
    """
    return dt.strftime('%Y-%m-%d %H:%M')


def parse_datetime(dt_str: str):
    """
    解析日期时间字符串
    
    Args:
        dt_str: ISO格式的日期时间字符串
        
    Returns:
        datetime: 解析后的datetime对象
    """
    from datetime import datetime
    try:
        return datetime.fromisoformat(dt_str)
    except ValueError:
        return datetime.now()